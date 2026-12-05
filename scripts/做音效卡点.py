# -*- coding: utf-8 -*-
r"""按逐字时间把“音效卡点表”变成 sfx-pick 的 cues.json（2026-12-05 加，从《介绍总导演 skill》的 做cues.py 改成通用版）。

音效和画面用同一套时间：画面用 W(段,'词')，这里也写“第几段的哪个词”，两边自动对上；改稿重配后重跑就行。
用法：
  python 做音效卡点.py <作品文件夹> <卡点表.tsv>      → 输出 <作品>\音效\cues.json
  然后：python <sfx-pick>\scripts\sfx.py place cues.json --fps 30 --mix 音效轨.wav --length <片长秒>（在 <作品>\音效\ 里跑）
读：<作品>\字幕\words.json（做字幕.py 出的）、<作品>\配音\timings.json

卡点表.tsv：一行一个声音，用 Tab 分隔，# 开头是注释。列：
  段  位置  偏移秒  类型  音效  备注  [其他]
  - 段：从 1 数（跟稿子一致）。
  - 位置：一个词 = 念到这个词第一个字；“词#2”= 第 2 次出现；“词$”= 念完这个词；“40%”= 这段的百分之 40 处。
  - 偏移秒：在位置上再加减（例 0.25、-0.1），没有写 0。
  - 类型：click / ui / pop / whoosh / ding / impact / typing ……（sfx-pick 按类型给起步音量）。
  - 音效：相对 <作品>\音效\ 的路径；几个轮流用写成“a.mp3|b.mp3”。
  - 其他：可选，key=value 用空格隔开：align=peak（whoosh 用）、peak=-30、every=0.28 count=3、到=词（打字声：从位置一直打到这个词，count 个，自动算间隔）。
例：
  1	不写稿	0.25	click	sfx/error_004.ogg	写稿卡打叉
  2	9种	0	pop	sfx/pop.mp3	剩下三格一起亮
  9	Remotion	0	typing	sfx/key1.mp3|sfx/key2.mp3	写代码	到=把画面做出来$ count=6
  11	ShotCraft	0	whoosh	sfx/whoosh.mp3	镜头卡墙	align=peak
"""
import json, re, sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
if len(sys.argv) < 3:
    sys.exit(__doc__)
WORK, TABLE = Path(sys.argv[1]), Path(sys.argv[2])
WORDS = json.loads((WORK / '字幕' / 'words.json').read_text(encoding='utf-8'))
T = json.loads((WORK / '配音' / 'timings.json').read_text(encoding='utf-8'))
T = T if isinstance(T, list) else T.get('segments', T)
keep = lambda c: not re.match(r'[\s，。：；？！、“”"‘’（）,.:;?!()]', c)


def seg_ab(s):
    x = T[s]; return (x['start'], x['end']) if 'start' in x else (x['a'], x['b'])


def pos(s, p):
    """位置 → 秒。s 从 0 数。"""
    if p.endswith('%'):
        a, b = seg_ab(s); return a + (b - a) * float(p[:-1]) / 100
    end = p.endswith('$'); p = p.rstrip('$')
    nth = 1
    if '#' in p:
        p, n = p.split('#'); nth = int(n)
    key = ''.join(c for c in p if keep(c)); text = WORDS[s]['text']; i = -1
    for _ in range(nth):
        i = text.find(key, i + 1)
        if i < 0:
            sys.exit(f'第 {s + 1} 段找不到“{p}”（第 {nth} 个）。改稿后要改卡点表')
    if not end:
        return WORDS[s]['t'][i]
    j = i + len(key)
    return WORDS[s]['t'][j] if j < len(WORDS[s]['t']) else seg_ab(s)[1]


cues = []
for ln, line in enumerate(TABLE.read_text(encoding='utf-8-sig').splitlines(), 1):
    if not line.strip() or line.lstrip().startswith('#'):
        continue
    col = line.split('\t')
    if len(col) < 6:
        sys.exit(f'卡点表第 {ln} 行少列（要 Tab 分隔：段 位置 偏移 类型 音效 备注）：{line}')
    s = int(col[0]) - 1
    at = pos(s, col[1].strip()) + float(col[2] or 0)
    sfx = [x.strip() for x in col[4].split('|')]
    c = {'at': round(at, 3), 'kind': col[3].strip(), 'sfx': sfx if len(sfx) > 1 else sfx[0], 'note': col[5].strip()}
    for kv in (col[6].split() if len(col) > 6 else []):
        k, v = kv.split('=', 1)
        if k == '到':
            c['_to'] = round(pos(s, v), 3)
        elif k == 'align':
            c['align'] = v
        else:
            c[k] = float(v) if k != 'count' else int(v)
    if '_to' in c:  # 打字声：从 at 打到“到”，count 个
        n = c.get('count', 6); to = c.pop('_to')
        if n > 1 and to > at:
            c['every'] = round((to - at) / (n - 1), 3); c['count'] = n
    cues.append(c)
cues.sort(key=lambda x: x['at'])
out = WORK / '音效' / 'cues.json'
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(cues, ensure_ascii=False, indent=1), encoding='utf-8')
print(f'{len(cues)} 条 → {out}')
