# 文字检查（2026-12-03 加，学 OpenMotion 自带检查：它查出过对比度 1.22:1、字小于 28px、字幕停 1.6 秒读不完，
# 这几样“画面检查.py”看不出来）。渲染完和画面检查.py 一起跑。
#
# 用法（要先装 rapidocr_onnxruntime、numpy，见 README）：
#   python -I 文字检查.py <视频.mp4> [--每秒 2] [--字幕区 0.22]
#
# 三项：
# 1. 字太小：每个识别到的文字框估字号（框高 ÷ 1.25），按短边 1080 换算，小于 28 像素且停留 ≥0.5 秒的列出来。
#    截图、录屏里本来就小的字也会被列出——看一眼是不是截图，是就不用管（规矩：截图放小窗里，主要信息自己画）。
# 2. 对比度低：框里的像素按亮度分成字和底两团，算 WCAG 对比度，低于 3:1 的列出来（浅色字配浅底最常见）。
# 3. 字幕停太短：画面底部字幕区里同一句字幕连续出现的时长，少于 0.5 秒 + 每字 0.15 秒 的列出来。
#    片尾最后 1 秒不算。字幕区默认底部 22%（横竖屏品牌壳字幕都在这里）。
import argparse
import difflib
import json
import re
import subprocess
import sys

import numpy as np

import os
FF = os.environ.get('FFMPEG', 'ffmpeg')    # ffmpeg 不在 PATH 里就设环境变量 FFMPEG=完整路径
FP = os.environ.get('FFPROBE', 'ffprobe')  # 同上，FFPROBE


def probe(path):
    out = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration',
                          '-of', 'json', path], capture_output=True, check=True).stdout
    j = json.loads(out)
    return j['streams'][0]['width'], j['streams'][0]['height'], float(j['format']['duration'])


def frames(path, w, h, fps):
    cmd = [FF, '-v', 'error', '-i', path, '-vf', f'fps={fps},scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 3)
    return np.frombuffer(raw[: n * w * h * 3], dtype=np.uint8).reshape(n, h, w, 3)


def lum(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def contrast(crop):
    """框里大多数像素是底：底 = 亮度中位数；字 = 离底最远的那一头（第 3 或第 97 百分位，避开抗锯齿边把字拉暗）。
    返回 WCAG 对比度。"""
    L = lum(crop.reshape(-1, 3).astype(np.float64))
    if L.size < 50:
        return None
    bg = np.median(L)
    lo, hi = np.percentile(L, 3), np.percentile(L, 97)
    ink = hi if hi - bg > bg - lo else lo
    a, b = max(bg, ink), min(bg, ink)
    return (a + 0.05) / (b + 0.05)


def norm(t):
    return re.sub(r'[\s，。、：；！？,.!?:;“”"\'·…\-—]', '', t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--每秒', dest='fps', type=float, default=2)
    ap.add_argument('--字幕区', dest='sub', type=float, default=0.22)
    ap.add_argument('--最小字号', dest='minpx', type=float, default=28)
    ap.add_argument('--对比度', dest='minc', type=float, default=3.0)
    # 12-04 加：故意做小的区域（例如右上角九格小图标）不查，格式 x,y,w,h（按视频原尺寸像素），可写多个
    ap.add_argument('--忽略区域', dest='ignore', action='append', default=[], help='x,y,w,h，可重复')
    a = ap.parse_args()
    ign = [tuple(int(v) for v in r.split(',')) for r in a.ignore]
    sys.stdout.reconfigure(encoding='utf-8')  # -I 运行时不认 PYTHONUTF8，中文会按 GBK 打印出错

    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR()
    W, H, dur = probe(a.video)
    s = 1080 / min(W, H)  # 换算到短边 1080
    fr = frames(a.video, W, H, a.fps)
    step = 1 / a.fps
    small, lowc, subs = {}, {}, []
    for i, img in enumerate(fr):
        t = i * step
        res, _ = ocr(img)
        sub_txt = []
        for box, txt, score in (res or []):
            txt = txt.strip()
            if float(score) < 0.6 or len(norm(txt)) < 2:
                continue
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            x0, x1, y0, y1 = int(max(0, min(xs))), int(min(W, max(xs))), int(max(0, min(ys))), int(min(H, max(ys)))
            if x1 - x0 < 4 or y1 - y0 < 4:
                continue
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if any(rx <= cx <= rx + rw and ry <= cy <= ry + rh for rx, ry, rw, rh in ign):
                continue
            px = (y1 - y0) / 1.25 * s
            # 字幕：在底部字幕区、字够大、水平居中（页脚、角落小注、截图里的字不算）
            in_sub = y0 > H * (1 - a.sub) and px >= 36 and abs((x0 + x1) / 2 - W / 2) < W * 0.2 and norm(txt) != norm(os.environ.get('MV_SIGNATURE', '')) # 片尾落款不算字幕（环境变量 MV_SIGNATURE 写你的账号名）
            if in_sub:
                sub_txt.append((x0, txt))
            if px < a.minpx and not in_sub:
                small.setdefault(norm(txt), {'txt': txt, 't': [], 'px': px})['t'].append(t)
            c = contrast(img[y0:y1, x0:x1])
            if c is not None and c < a.minc:
                lowc.setdefault(norm(txt), {'txt': txt, 't': [], 'c': c})['t'].append(t)
        subs.append(norm(''.join(x for _, x in sorted(sub_txt))))

    def ranges(ts):
        ts = sorted(ts)
        out, a0, prev = [], ts[0], ts[0]
        for t in ts[1:]:
            if t - prev > step * 1.5:
                out.append((a0, prev + step)); a0 = t
            prev = t
        out.append((a0, prev + step))
        return out

    def show(title, d, key, fmt, limit=20, min_len=0.5):
        rows = []
        for v in d.values():
            for r0, r1 in ranges(v['t']):
                if r1 - r0 >= min_len:
                    rows.append((r0, r1, v['txt'], v[key]))
        print(f'【{title}】{len(rows)} 处' + ('' if rows else '，没有。'))
        for r0, r1, txt, val in sorted(rows, key=lambda r: r[3])[:limit]:
            print(f'  {r0:5.1f}～{r1:5.1f} 秒  {fmt(val)}  {txt[:30]}')
        if len(rows) > limit:
            print(f'  ……还有 {len(rows) - limit} 处（按严重程度只列前 {limit}）')

    # 小于 20px 的几乎都是截图、录屏里本来就小的字：只汇总一行；20～28px 的最可能是自己写画面时字号设小了，逐条列
    tiny = {k: v for k, v in small.items() if v['px'] < 20}
    mid = {k: v for k, v in small.items() if v['px'] >= 20}
    if tiny:
        ts = sorted(t for v in tiny.values() for t in v['t'])
        print(f'【极小字（< 20 像素，多半是截图里的字）】{len(tiny)} 段文字，出现在 {ts[0]:.1f}～{ts[-1]:.1f} 秒之间——看一眼是不是截图，是就不用管')
    show(f'字偏小（20～{a.minpx:g} 像素，按短边 1080 算）', mid, 'px', lambda v: f'约 {v:4.1f}px')
    # 对比度只报停留 ≥1 秒的：转场淡入淡出、甩动模糊那半秒不算（12-04 实跑误报）
    show(f'对比度低（< {a.minc:g}:1，停留 ≥1 秒）', lowc, 'c', lambda v: f'{v:4.2f}:1', min_len=1.0)

    # 字幕停留：连续相同（或很像）的字幕合成一段
    segs, cur, t0 = [], None, 0
    for i, txt in enumerate(subs + ['']):
        same = cur is not None and txt and difflib.SequenceMatcher(None, cur, txt).ratio() > 0.8
        if not same:
            if cur:
                segs.append((t0, i * step, cur))
            cur, t0 = (txt or None), i * step
    bad = [(a0, b0, x) for a0, b0, x in segs if b0 < dur - 1 and (b0 - a0) + step * 0.5 < 0.5 + 0.15 * len(x)]
    print(f'【字幕停太短（少于 0.5 秒 + 每字 0.15 秒）】{len(bad)} 处' + ('' if bad else '，没有。'))
    for a0, b0, x in bad[:20]:
        print(f'  {a0:5.1f}～{b0:5.1f} 秒  停约 {b0 - a0:.1f} 秒，要 {0.5 + 0.15 * len(x):.1f} 秒  {x[:24]}')
    print(f'（字幕共识别到 {len(segs)} 段；每秒抽 {a.fps:g} 帧，时长误差约 ±{step:.1f} 秒）')


if __name__ == '__main__':
    sys.exit(main())
