# -*- coding: utf-8 -*-
"""配音“第三版”后期（2026-11-26 用户看完《6 个 skill 怎么选》整片后定的声音，以后默认都做）。

第一版音色（dub.py，不加音色描述）拼好整篇后，对 full.wav 整条做：
  ① 提速（默认 1.1 倍，atempo，不变调）
  ② Praat 把音调起伏压到 0.78 倍、整体低 1 个半音（同目录 压起伏.py，parselmouth GPL-3，uv 临时装）
  ③ EQ：160Hz +2dB、3500Hz -2dB → loudnorm I=-16 TP=-1.5 LRA=8
输出 24kHz 单声道 wav，同名再出一份 mp3 给用户试听。

注意：提速会改变时长，timings.json 要按新时长重算——推荐的做法是先对各段 seg_XX.wav 提速、
再用 dub.py 全文 --only 99 拼接（timings 自然就对），最后本脚本加 --提速 1 只做 ②③。

用法：
  python voice_post.py 输入.wav 输出.wav [--提速 1.1] [--起伏 0.78] [--半音 -1]
  python voice_post.py --段 <seg文件夹> <输出文件夹> [--提速 1.1]   只给各段提速（拼接前用）
"""
import argparse, os, subprocess, sys, tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
FF = os.environ.get('FFMPEG', 'ffmpeg')
UV = os.environ.get('UV', 'uv')  # uv 不在 PATH 里就设环境变量 UV=完整路径
PRAAT = str(Path(__file__).with_name('压起伏.py'))
EQ = 'equalizer=f=160:t=q:w=1.0:g=2,equalizer=f=3500:t=q:w=1.0:g=-2,loudnorm=I=-16:TP=-1.5:LRA=8'


def ff(*a):
    subprocess.run([FF, '-hide_banner', '-y', '-loglevel', 'error', *map(str, a)], check=True)


def speed(src, dst, k):
    ff('-i', src, '-af', f'atempo={k}', '-ar', '24000', '-ac', '1', dst)


def post(src, dst, k, pitch_k, semi):
    with tempfile.TemporaryDirectory() as d:
        a = Path(d) / 'a.wav'
        if k != 1:
            speed(src, a, k)
        else:
            a = Path(src)
        mid = Path(d) / 'p.wav'
        subprocess.run([UV, 'run', '--no-project', '--python', '3.12', '--with', 'praat-parselmouth',
                        'python', PRAAT, str(a), str(mid), str(pitch_k), str(semi)], check=True,
                       env=dict(os.environ))
        ff('-i', mid, '-af', EQ, '-ar', '24000', '-ac', '1', dst)
    if str(dst).lower().endswith('.wav'):
        ff('-i', dst, '-q:a', '3', Path(dst).with_suffix('.mp3'))
    print('好了', dst, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('src'); p.add_argument('dst')
    p.add_argument('--段', action='store_true', help='src/dst 是文件夹：只给里面的 seg_*.wav 提速')
    p.add_argument('--提速', type=float, default=1.1)
    p.add_argument('--起伏', type=float, default=0.78)
    p.add_argument('--半音', type=float, default=-1)
    a = p.parse_args()
    if a.段:
        out = Path(a.dst); out.mkdir(parents=True, exist_ok=True)
        for f in sorted(Path(a.src).glob('seg_*.wav')):
            speed(f, out / f.name, a.提速)
        print('各段已提速', a.提速, '→', out)
    else:
        post(a.src, a.dst, a.提速, a.起伏, a.半音)
