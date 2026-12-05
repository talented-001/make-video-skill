# -*- coding: utf-8 -*-
"""给配音或视频垫背景音乐：默认全程固定音量（说话时不压低），开头淡入、结尾淡出，音乐不够长就两遍交叉淡化接长。

2026-12-05 改：用户听《介绍总导演 skill》说“我每次说话它都会变小的话，感觉这个节奏怪怪的”，
在固定 -30 / -33 两档里选了 -33。所以默认改成固定音量 -33 LUFS；旧的“说话时压低”留作 --压低。
响度全用测出来的固定增益 + 限幅，不用单遍 loudnorm（它会让音量跟着内容起伏）。

用法：
  python mix_music.py <配音.wav 或 视频.mp4> <配乐.mp3> <输出.wav/.mp4> [--音效 音效轨.wav] [--音乐音量 -33] [--从第几秒 0] [--响度 -14] [--压低]

  - 输入是视频：画面原样复制，只把它的声音和音乐混在一起，输出 mp4。
  - --音乐音量：音乐本身的响度（LUFS），默认 -33（固定）。觉得音乐太轻调到 -30，太吵调到 -36。
  - --从第几秒：从曲子的第几秒开始用（跳过前奏）。
  - --响度：成片整体响度，抖音建议 -14；峰值限在约 -1 dB。
  - --音效：sfx-pick `place --mix` 出的音效轨，原样加到配音上再垫音乐（一步出成片，不用另外混）。
  - --压低：旧做法，说话时音乐自动压低（此时音乐音量建议 -27）。用户没要求就不用。
配乐库：自己准备（例如放在 <工作区>\\素材库\\配乐\\，清单和署名写进 配乐清单.json，格式见 README；用了哪首，署名写进视频简介）。
"""
import argparse, re, subprocess, sys, tempfile
from pathlib import Path

import os
FF = os.environ.get('FFMPEG', 'ffmpeg')    # ffmpeg 不在 PATH 里就设环境变量 FFMPEG=完整路径
FP = os.environ.get('FFPROBE', 'ffprobe')  # 同上，FFPROBE
XF = 3.0  # 曲子不够长时，两遍之间交叉淡化的秒数


def duration(p):
    return float(subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)],
                                capture_output=True, text=True, check=True).stdout.strip())


def lufs(p):
    """测整体响度（LUFS）。"""
    err = subprocess.run([FF, '-hide_banner', '-nostats', '-i', str(p), '-af', 'ebur128', '-f', 'null', '-'],
                         capture_output=True, text=True, encoding='utf-8', errors='replace').stderr
    vals = re.findall(r'^\s+I:\s+(-?[\d.]+) LUFS', err, re.M)
    if not vals:
        sys.exit(f'测不出响度：{p}')
    return float(vals[-1])


def run(cmd):
    subprocess.run([FF, '-hide_banner', '-y', '-loglevel', 'error', *cmd], check=True)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('music'); ap.add_argument('out')
    ap.add_argument('--音乐音量', dest='mvol', type=float, default=None)
    ap.add_argument('--从第几秒', dest='start', type=float, default=0)
    ap.add_argument('--响度', dest='lufs', type=float, default=-14)
    ap.add_argument('--压低', dest='duck', action='store_true')
    ap.add_argument('--音效', dest='sfx', default=None)
    a = ap.parse_args()
    mvol = a.mvol if a.mvol is not None else (-27 if a.duck else -33)
    src, out = Path(a.src), Path(a.out)
    is_video = src.suffix.lower() in ('.mp4', '.mov', '.mkv', '.webm')
    d = duration(src)
    mdur = duration(a.music) - a.start

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # 1) 音乐接够长度：不够就 n 遍交叉淡化接起来，再截到片长、淡入淡出
        n = 1
        while n * mdur - (n - 1) * XF < d:
            n += 1
        ins, fl = [], []
        for k in range(n):
            ins += ['-ss', str(a.start), '-i', str(a.music)]
        prev = '0:a'
        for k in range(1, n):
            fl.append(f'[{prev}][{k}:a]acrossfade=d={XF}[x{k}]')
            prev = f'x{k}'
        fl.append(f'[{prev}]atrim=0:{d:.3f},afade=t=in:d=1,afade=t=out:st={max(0, d - 3):.3f}:d=3,'
                  f'aformat=sample_rates=48000:channel_layouts=stereo[m]')
        m = tmp / 'm.wav'
        run([*ins, '-filter_complex', ';'.join(fl), '-map', '[m]', str(m)])
        # 2) 音乐用固定增益调到目标响度
        g = mvol - lufs(m)
        # 原声（配音）+ 音效轨（sfx-pick place --mix 出的，原样加进来，不触发压低）
        if a.sfx:
            base = ('[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[v0][sc];'
                    '[2:a]aformat=sample_rates=48000:channel_layouts=stereo[s];[v0][s]amix=inputs=2:duration=first:normalize=0[v];')
        else:
            base = '[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[v][sc];'
        if a.duck:
            fc = (base + f'[1:a]volume={g:.2f}dB[m0];[m0][sc]sidechaincompress=threshold=0.03:ratio=6:attack=80:release=600[m];'
                  f'[v][m]amix=inputs=2:duration=first:normalize=0[o]')
        else:
            fc = base + f'[sc]anullsink;[1:a]volume={g:.2f}dB[m];[v][m]amix=inputs=2:duration=first:normalize=0[o]'
        mix = tmp / 'mix.wav'
        run(['-i', str(src), '-i', str(m), *(['-i', a.sfx] if a.sfx else []), '-filter_complex', fc, '-map', '[o]', str(mix)])
        # 3) 整体用固定增益调到目标响度 + 限幅（峰值约 -1 dB）
        g2 = a.lufs - lufs(mix)
        fin = f'volume={g2:.2f}dB,alimiter=limit=0.89:level=disabled'
        if is_video:
            run(['-i', str(src), '-i', str(mix), '-filter_complex', f'[1:a]{fin}[o]', '-map', '0:v', '-map', '[o]',
                 '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', str(out)])
        else:
            run(['-i', str(mix), '-af', fin, '-ar', '48000', str(out)])
    print(f'好了：{out}（{d:.1f} 秒；音乐 {"说话时压低" if a.duck else "固定音量"} {mvol} LUFS，接了 {n} 遍；成片 {a.lufs} LUFS）')


if __name__ == '__main__':
    main()
