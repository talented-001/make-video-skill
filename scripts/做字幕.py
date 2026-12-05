# -*- coding: utf-8 -*-
r"""按稿子标点切字幕小句 + 出逐字时间（2026-12-05 从《介绍总导演 skill》那条的作品脚本改成通用版）。

用法（在 fix_subs.py 之后跑）：
  python 做字幕.py <作品文件夹> [--拆 "、日更" "和 Motion" ...]

读：<作品>\字幕\字幕.srt（fix_subs 换成原文后的）、<作品>\念稿-纯文字.txt（一段一行）
写：<作品>\字幕\subs.json   字幕小句 [{a,b,text,seg}]，按稿子的逗号句号切，<1 秒的并到相邻句（合起来 ≤15 字）
    <作品>\字幕\words.json  逐字时间 [{text, t:[每个字的开始秒]}]，一段一项（不含标点）
两个都复制到画面代码目录（例如 video-samples\src\<代号>\），画面里用“第几段的哪个词”取时间
（写法见 video-samples\src\director04\shared.tsx 的 W / WE）。
--拆：某句太长（>15 字）又没有标点时，在这些词前面断开（词本身留在后一句，开头的“、”和空格去掉）。
屏幕上打“长”“短”标记的行要看一眼，必要时加 --拆 再跑。
"""
import argparse, json, re, sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
ap = argparse.ArgumentParser()
ap.add_argument('work')
ap.add_argument('--拆', dest='split', nargs='*', default=[])
a = ap.parse_args()
W = Path(a.work)


def ts(s):
    h, m, r = s.split(':'); sec, ms = r.split(',')
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000


keep = lambda c: not re.match(r'[\s，。：；？！、“”"‘’（）,.:;?!()]', c)

ents = []
for b in (W / '字幕' / '字幕.srt').read_text(encoding='utf-8-sig').strip().split('\n\n'):
    L = b.split('\n'); x, y = L[1].split(' --> ')
    ents.append((ts(x), ts(y), ''.join(L[2:])))
chars = []  # 每个字的 (开始, 结束)，在识别字幕的时间里按字数平均插值
for x, y, t in ents:
    k = [c for c in t if keep(c)]; n = len(k)
    for i in range(n):
        chars.append((x + (y - x) * i / n, x + (y - x) * (i + 1) / n))
lines = [l.strip() for l in (W / '念稿-纯文字.txt').read_text(encoding='utf-8-sig').splitlines() if l.strip()]
tot = sum(len([c for c in l if keep(c)]) for l in lines)
print('稿字数', tot, '识别字数', len(chars))
if tot != len(chars):
    sys.exit('字数对不上：先确认 字幕.srt 是 fix_subs.py 换成原文后的那份')

out, pos = [], 0
for li, l in enumerate(lines):
    parts = [p.strip() for p in re.split(r'(?<=[，。：；？！])', l) if p.strip()]
    q = []
    for p in parts:
        for m in a.split:
            if m in p and p.index(m) > 0:
                i = p.index(m); q += [p[:i], p[i:].lstrip('、 ')]; break
        else:
            q.append(p)
    segs = []
    for p in q:
        n = len([c for c in p if keep(c)])
        segs.append([chars[pos][0], chars[pos + n - 1][1], re.sub(r'[，。：；]$', '', p)]); pos += n
    i = 0
    while i < len(segs):  # 太短（<1 秒）的并到相邻句（同段、合起来不超过 15 字）
        s = segs[i]
        if s[1] - s[0] < 1.0:
            j = i + 1 if i + 1 < len(segs) else i - 1
            if j >= 0 and j != i and len(s[2]) + len(segs[j][2]) <= 15:
                x, y = sorted([i, j])
                sep = '' if re.search(r'[？！]$', segs[x][2]) else '，'
                segs[x] = [segs[x][0], segs[y][1], segs[x][2] + sep + segs[y][2]]
                del segs[y]; continue
        i += 1
    for s in segs:
        out.append({'a': round(s[0], 3), 'b': round(s[1], 3), 'text': s[2], 'seg': li})
for s in out:
    flag = ('长' if len(s['text']) > 15 else '') + ('短' if s['b'] - s['a'] < 1.0 else '')
    print(f"{s['seg'] + 1:>2} {s['a']:7.2f}-{s['b']:7.2f} {len(s['text']):>2}字 {flag} {s['text']}")
(W / '字幕' / 'subs.json').write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding='utf-8')

words, pos = [], 0
for l in lines:
    k = [c for c in l if keep(c)]
    words.append({'text': ''.join(k), 't': [round(chars[pos + i][0], 3) for i in range(len(k))]}); pos += len(k)
(W / '字幕' / 'words.json').write_text(json.dumps(words, ensure_ascii=False), encoding='utf-8')
print('字幕 →', W / '字幕' / 'subs.json', '；逐字时间 →', W / '字幕' / 'words.json')
