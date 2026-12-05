# 画面自动检查（2026-11-21 做第 2 集时写的，以后每集渲染完都跑一遍）
#
# 用法：python 画面检查.py <视频.mp4> [--底部不算 0.22] [--边距 40]
#
# 检查两件事：
# 1. 干等：每秒抽 5 帧小灰度图，相邻两帧平均差 < 0.6、连续 1.6 秒以上，就算画面"干等"。
#    底部字幕区不算（默认去掉底部 22%，整集带字幕时用默认；单独的样片可以设 0）。
# 2. 出界：贴纸风的文字和图形都有白色描边。如果离画面边缘 <边距> 像素以内出现一片纯白，
#    多半是贴纸被挤出了画面（第 2 集 v1 的"桶"字就是这样）。其他风格没有白边，这项只作参考。
#
# 2026-11-22 加的（学 FredTalk 的出片自检：0 闪帧、0 黑场、0 亮度突变、每 4-6 秒换一次、每秒一张图看完）：
# 3. 闪帧：某一帧和前后两帧都差很多、前后两帧却差不多 → 中间那帧是一闪而过的错帧。
# 4. 黑场：整帧几乎全黑。开头/结尾 0.5 秒内的单独列出（淡入淡出，一般正常）。
# 5. 亮度突变：相邻两帧平均亮度差超过 70（满分 255），比如黑底硬切白底，看着刺眼。
# 6. 久不换：画面和 1 秒前比没有明显变化、累计超过 6 秒 → 同一个布局待太久（规矩：每 4-6 秒换一次）。
#    和"干等"不同：干等是完全不动，久不换是一直有小动作但布局没变。
# 7. 联系表（加 --联系表 <文件夹> 才做）：每秒截一张、30 张拼一页、左上角标秒数，
#    出片前 Claude 要把每一页都看完，逐秒核对画面。
import argparse
import json
import os
import subprocess
import sys

import numpy as np

import os
FF = os.environ.get('FFMPEG', 'ffmpeg')    # ffmpeg 不在 PATH 里就设环境变量 FFMPEG=完整路径
FP = os.environ.get('FFPROBE', 'ffprobe')  # 同上，FFPROBE


def probe(path):
    out = subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,avg_frame_rate',
                          '-of', 'json', path], capture_output=True, check=True).stdout
    s = json.loads(out)['streams'][0]
    n, d = s['avg_frame_rate'].split('/')
    return s['width'], s['height'], float(n) / float(d)


def runs(mask, min_len=1):
    """把布尔数组里连续为 True 的段落找出来，返回 [(开始下标, 结束下标(不含))]。"""
    out, i = [], 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j < len(mask) and mask[j]:
                j += 1
            if j - i >= min_len:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def frames(path, w, h, fps, gray):
    pix = 'gray' if gray else 'rgb24'
    ch = 1 if gray else 3
    cmd = [FF, '-v', 'error', '-i', path, '-vf', f'fps={fps},scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', pix, '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (w * h * ch)
    a = np.frombuffer(raw[: n * w * h * ch], dtype=np.uint8)
    return a.reshape(n, h, w) if gray else a.reshape(n, h, w, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--底部不算', dest='bottom', type=float, default=0.22)
    ap.add_argument('--边距', dest='margin', type=int, default=40)
    ap.add_argument('--联系表', dest='sheet', default=None, help='每秒一张的联系表输出到这个文件夹')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    W, H, rate = probe(a.video)
    sw = 108
    sh = int(round(sw * H / W / 2)) * 2  # 按原画幅比例缩小（横屏、竖屏都行）

    # ---- 干等 ----
    fps = 5
    g = frames(a.video, sw, sh, fps, True).astype(np.float32)
    keep = int(sh * (1 - a.bottom))
    d = np.abs(np.diff(g[:, :keep], axis=0)).mean(axis=(1, 2))
    still = d < 0.6
    found = []
    i = 0
    while i < len(still):
        if still[i]:
            j = i
            while j < len(still) and still[j]:
                j += 1
            if (j - i) / fps >= 1.6:
                found.append((i / fps, (j + 1) / fps))
            i = j
        else:
            i += 1
    print(f'【干等】共 {len(g) / fps:.1f} 秒，', end='')
    if found:
        print(f'{len(found)} 处：')
        for s, e in found:
            print(f'  {s:.1f}～{e:.1f} 秒（{e - s:.1f} 秒不动）')
    else:
        print('没有。')

    # ---- 久不换（和 1 秒前比，布局有没有明显变化）----
    lag = fps
    d1 = np.abs(g[lag:, :keep] - g[:-lag, :keep]).mean(axis=(1, 2))
    changed = np.concatenate([np.ones(lag, bool), d1 >= 6])
    long_same = [(s / fps, e / fps) for s, e in runs(~changed) if (e - s) / fps > 6]
    print('【久不换】', end='')
    if long_same:
        print(f'{len(long_same)} 处超过 6 秒布局没大变化（规矩：每 4-6 秒换一次，看是不是该加新画面）：')
        for s, e in long_same:
            print(f'  {s:.1f}～{e:.1f} 秒（{e - s:.1f} 秒）')
    else:
        print('没有，每 6 秒内都有明显的画面变化。')

    # ---- 闪帧、黑场、亮度突变（按原帧率逐帧看）----
    fg = frames(a.video, 54, max(2, int(round(54 * H / W / 2)) * 2), rate, True).astype(np.float32)
    fkeep = int(fg.shape[1] * (1 - a.bottom))
    body = fg[:, :fkeep]
    n = len(body)
    dur = n / rate
    dd = np.abs(np.diff(body, axis=0)).mean(axis=(1, 2))           # dd[i] = 第 i 帧和第 i+1 帧的差
    skip = np.abs(body[2:] - body[:-2]).mean(axis=(1, 2))          # skip[i] = 第 i 帧和第 i+2 帧的差
    flash = [i + 1 for i in range(n - 2) if dd[i] > 25 and dd[i + 1] > 25 and skip[i] < min(dd[i], dd[i + 1]) / 3]
    print('【闪帧】', end='')
    if flash:
        print(f'{len(flash)} 帧（要改）：' + '、'.join(f'{i / rate:.2f} 秒' for i in flash))
    else:
        print('没有。')

    lum = fg.mean(axis=(1, 2))  # 黑场看整帧（字幕也算）
    # 又暗又"平"才算黑场；夜景地图这种暗底带亮点的（FredTalk 6.9 秒：平均 9、起伏 17）不算
    black = runs((lum < 10) & (fg.std(axis=(1, 2)) < 4))
    inner = [(s, e) for s, e in black if s / rate > 0.5 and e / rate < dur - 0.5]
    edge = [(s, e) for s, e in black if (s, e) not in inner]
    print('【黑场】', end='')
    if inner:
        print(f'{len(inner)} 处（要改）：' + '、'.join(f'{s / rate:.2f}～{e / rate:.2f} 秒' for s, e in inner))
    else:
        print('没有。')
    if edge:
        print('  开头/结尾的黑帧（淡入淡出，一般正常）：' + '、'.join(f'{s / rate:.2f}～{e / rate:.2f} 秒' for s, e in edge))

    jl = np.abs(np.diff(lum))
    jumps = [i + 1 for i in np.where(jl > 70)[0]]
    print('【亮度突变】', end='')
    if jumps:
        print(f'{len(jumps)} 处（暗亮硬切，看是不是刺眼，必要时改成渐变）：' + '、'.join(f'{i / rate:.2f} 秒（{lum[i - 1]:.0f}→{lum[i]:.0f}）' for i in jumps))
    else:
        print('没有。')

    # ---- 出界（贴纸白边贴到画面边缘）----
    w, h = 540, int(round(540 * H / W / 2)) * 2  # 半分辨率，边距也减半
    m = max(2, a.margin // 2)
    c = frames(a.video, w, h, 5, False)
    white = (c >= 245).all(axis=3)
    hits = []
    for k in range(len(c)):
        edge = np.concatenate([white[k, :, :m].ravel(), white[k, :, -m:].ravel(), white[k, :m, :].ravel(), white[k, -m:, :].ravel()])
        n = int(edge.sum())
        if n > 40:
            side = []
            if white[k, :, :m].sum() > 20: side.append('左')
            if white[k, :, -m:].sum() > 20: side.append('右')
            if white[k, :m, :].sum() > 20: side.append('上')
            if white[k, -m:, :].sum() > 20: side.append('下')
            hits.append((k / 5, ''.join(side)))
    # 合并连续的时间点；只出现一下（≤0.2 秒）的多半是贴纸弹入时放大擦边，单独列出
    groups = []
    for t, s in hits:
        if groups and t - groups[-1][1] <= 0.21:
            groups[-1][1] = t
            if s not in groups[-1][2]:
                groups[-1][2] += s
        else:
            groups.append([t, t, s])
    real = [g for g in groups if g[1] - g[0] >= 0.39]
    flash = [g for g in groups if g[1] - g[0] < 0.39]
    print('【出界】', end='')
    if real:
        print(f'{len(real)} 处持续贴到边缘（要改）：')
        for s, e, side in real:
            print(f'  {s:.1f}～{e:.1f} 秒，{side}边')
    else:
        print(f'没有持续出界（离边缘 {a.margin} 像素内）。')
    if flash:
        print('  另外弹入瞬间擦边（0.2 秒，一般不用管）：' + '、'.join(f'{s:.1f} 秒{side}边' for s, e, side in flash))

    if a.sheet:
        contact_sheets(a.video, a.sheet, W, H)


def contact_sheets(video, out_dir, W, H):
    """每秒一张，30 张一页（横屏 6×5，竖屏 10×3），左上角标秒数。"""
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(out_dir, exist_ok=True)
    tw = 320 if W > H else 180
    th = int(round(tw * H / W / 2)) * 2
    imgs = frames(video, tw, th, 1, False)
    cols = 6 if W > H else 10
    per = 30
    try:
        font = ImageFont.truetype(os.environ.get('MV_FONT', r'C:\Windows\Fonts\msyhbd.ttc'), 22)
    except OSError:
        font = ImageFont.load_default()
    pages = []
    for p in range(0, len(imgs), per):
        chunk = imgs[p:p + per]
        rows = (len(chunk) + cols - 1) // cols
        sheet = Image.new('RGB', (cols * (tw + 4) + 4, rows * (th + 4) + 4), (40, 40, 40))
        dr = ImageDraw.Draw(sheet)
        for k, im in enumerate(chunk):
            x, y = 4 + (k % cols) * (tw + 4), 4 + (k // cols) * (th + 4)
            sheet.paste(Image.fromarray(im), (x, y))
            t = p + k
            label = f'{t // 60}:{t % 60:02d}'
            dr.rectangle([x, y, x + 62, y + 28], fill=(0, 0, 0))
            dr.text((x + 4, y + 2), label, fill=(255, 255, 0), font=font)
        name = os.path.join(out_dir, f'联系表_{p // 60:02d}m{p % 60:02d}s.jpg')
        sheet.save(name, quality=85)
        pages.append(name)
    print(f'【联系表】每秒一张，共 {len(imgs)} 张、{len(pages)} 页，在 {out_dir}，出片前逐页看完：')
    for n in pages:
        print('  ' + os.path.basename(n))


if __name__ == '__main__':
    main()
