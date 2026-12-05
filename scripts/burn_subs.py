# -*- coding: utf-8 -*-
"""把（校对过的）srt 字幕烧进视频：白字黑边、微软雅黑粗体，竖屏放在画面约 78% 高度（避开抖音底部的标题和按钮）。

用法：python burn_subs.py <视频.mp4> <字幕.srt> <输出.mp4> [--字号 0] [--高度 0.78] [--crf 18]
  --字号 0 表示自动：竖屏约 66 像素（一行 14 个字正好在安全区内），横屏约 54 像素。
  --高度：字幕底边在画面的什么位置（0.78 = 从上往下 78%）。
  发布版用 --crf 16。
"""
import argparse, shutil, subprocess, sys, tempfile
from pathlib import Path

import os
FF = os.environ.get('FFMPEG', 'ffmpeg')    # ffmpeg 不在 PATH 里就设环境变量 FFMPEG=完整路径
FP = os.environ.get('FFPROBE', 'ffprobe')  # 同上，FFPROBE


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('video'); ap.add_argument('srt'); ap.add_argument('out')
    ap.add_argument('--字号', dest='size', type=int, default=0)
    ap.add_argument('--高度', dest='pos', type=float, default=0.78)
    ap.add_argument('--crf', type=int, default=18)
    a = ap.parse_args()
    w, h = map(int, subprocess.run([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                                    '-of', 'csv=p=0:s=x', a.video], capture_output=True, text=True).stdout.strip().split('x'))
    px = a.size or (round(w * 0.061) if h > w else round(h * 0.05))
    # libass 给 srt 用的坐标系高度是 288，按比例换算
    fs = px * 288 / h
    mv = (1 - a.pos) * 288
    style = (f"FontName=Microsoft YaHei,Bold=1,FontSize={fs:.1f},PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
             f"BorderStyle=1,Outline={max(1.0, fs / 9):.1f},Shadow=0,Alignment=2,MarginV={mv:.0f}")
    with tempfile.TemporaryDirectory() as tmp:  # 字幕滤镜对路径里的冒号、中文很挑剔，复制成简单文件名再用
        shutil.copy(a.srt, Path(tmp) / 's.srt')
        subprocess.run([FF, '-hide_banner', '-y', '-loglevel', 'error', '-i', str(Path(a.video).resolve()),
                        '-vf', f"subtitles=s.srt:charenc=UTF-8:force_style='{style}'",
                        '-c:v', 'libx264', '-crf', str(a.crf), '-preset', 'medium', '-c:a', 'copy',
                        str(Path(a.out).resolve())], cwd=tmp, check=True)
    print(f'好了：{a.out}（字幕 {px} 像素）')


if __name__ == '__main__':
    main()
