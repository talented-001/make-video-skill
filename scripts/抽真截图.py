# -*- coding: utf-8 -*-
r"""从这条片子自己的上一版成片里抽几帧当“真截图”，底部字幕区涂黑（2026-12-05 加）。

画面里讲到“画面、样片、成片”时放这些真截图，不画灰格子（规矩第四节第 16 条）。
用法：
  python 抽真截图.py <上一版成片.mp4> <输出文件夹> --秒 31 21 46 60 [--宽 640] [--涂黑起 0.835]
  例：python 抽真截图.py "<作品>\成片\整片.mp4" video-samples\public\<代号>\shots --秒 31 21 46
输出 s1.jpg、s2.jpg……（按给的秒数顺序）。挑颜色多、一眼看得出在讲什么的帧，别挑转场中间的。
--涂黑起：从画面高度的这个比例往下涂成底色（默认 0.835，横屏 1080 高约从 y=900 起，盖住字幕）。
画面里：从 video-samples\src\director04\Real.tsx 复制 Shot 组件，<Shot w={宽} t={秒} i={第几张} /> 或不给 i 轮播。
注意：截图里如果有别人的东西（脸、名字、作品），先登记进素材登记表再决定能不能放。
"""
import argparse, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image

sys.stdout.reconfigure(encoding='utf-8')
import os
FF = os.environ.get('FFMPEG', 'ffmpeg')    # ffmpeg 不在 PATH 里就设环境变量 FFMPEG=完整路径
ap = argparse.ArgumentParser()
ap.add_argument('video'); ap.add_argument('out')
ap.add_argument('--秒', dest='secs', type=float, nargs='+', required=True)
ap.add_argument('--宽', dest='w', type=int, default=640)
ap.add_argument('--涂黑起', dest='cut', type=float, default=0.835)
a = ap.parse_args()
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    for n, s in enumerate(a.secs, 1):
        raw = Path(tmp) / f'{n}.png'
        subprocess.run([FF, '-v', 'error', '-y', '-ss', str(s), '-i', a.video, '-frames:v', '1', '-vf', f'scale={a.w}:-2', str(raw)], check=True)
        im = Image.open(raw).convert('RGB')
        w, h = im.size
        y0 = int(h * a.cut)
        im.paste((16, 16, 16), (0, y0, w, h))
        dst = out / f's{n}.jpg'
        im.save(dst, quality=90)
        print(f'{dst}  ← {s} 秒')
