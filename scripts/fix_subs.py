# -*- coding: utf-8 -*-
"""把识别出来的字幕草稿换成稿子原文：时间用识别的，文字用稿子的（2026-11-21 做总览篇时写的）。

用法：python fix_subs.py <字幕草稿.srt> <念稿.txt> <输出.srt> [--显示 显示替换.txt]
  - 字幕草稿.srt：rough_cut.py 出的（给配音出字幕时加 --不压停顿 --不剪重说 --不剪口头语）。
  - 念稿.txt：配音用的稿子。按字对齐后，每条字幕的起止字换成稿子里对应的原文，标点保留在中间、去掉行尾。
  - --显示：可选的替换表，每行“念稿写法=字幕写法”，例如“十七秒=17秒”“二零二五年=2025年”，
    让配音读汉字、字幕显示阿拉伯数字。
对不齐的地方（相似度低于 0.6 的行）会打印出来，要人工看一下。
"""
import argparse, difflib, re, sys
from pathlib import Path

PUNCT_END = '，。！？、,.!?；;：:…"“”'


def norm_chars(s):
    """返回 (规范化字符, 对应原文下标)：只留汉字、字母、数字，字母小写。"""
    out, idx = [], []
    for i, ch in enumerate(s):
        if re.match(r'[\w]', ch) and ch != '_':
            out.append(ch.lower()); idx.append(i)
    return out, idx


CN = '零一二三四五六七八九'


def num_cn(m):
    """识别结果里的阿拉伯数字转成汉字读法，好和稿子对齐：2025年→二零二五年，281→二百八十一，1.6→一点六。"""
    s, nxt = m.group(0), m.string[m.end():m.end() + 1]
    if '.' in s:
        a, b = s.split('.', 1)
        return num_cn_int(a) + '点' + ''.join(CN[int(c)] for c in b)
    if nxt == '年' and len(s) == 4:
        return ''.join(CN[int(c)] for c in s)
    return num_cn_int(s)


def num_cn_int(s):
    n = int(s)
    if n == 0:
        return '零'
    out, units, zero = '', [(100000000, '亿'), (10000, '万'), (1000, '千'), (100, '百'), (10, '十'), (1, '')], False
    for u, name in units:
        d = n // u
        if d:
            if zero and out:
                out += '零'
            out += (num_cn_int(str(d)) if d >= 10 else CN[d]) + name
            n %= u; zero = False
        elif out:
            zero = True
    return out[1:] if out.startswith('一十') else out


def parse_srt(p):
    blocks = re.split(r'\n\s*\n', Path(p).read_text('utf-8-sig').strip())
    subs = []
    for b in blocks:
        ls = b.strip().splitlines()
        if len(ls) >= 3:
            subs.append([ls[1], ''.join(ls[2:])])
    return subs


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('srt'); ap.add_argument('script'); ap.add_argument('out')
    ap.add_argument('--显示', dest='show', default='')
    a = ap.parse_args()
    subs = parse_srt(a.srt)
    script = ''.join(l.strip() for l in Path(a.script).read_text('utf-8-sig').splitlines() if l.strip())
    S, sidx = norm_chars(script)
    S = ['二' if ch == '两' else ch for ch in S]  # “两/二”读法不同、意思一样，对齐时当成一个字
    # 识别文字拼起来，记下每条字幕在里面的起止
    A, owner = [], []
    for k, (_, t) in enumerate(subs):
        c, _ = norm_chars(re.sub(r'\d+(\.\d+)?', num_cn, t).replace('两', '二'))
        A += c; owner += [k] * len(c)
    # A 的每个字对应到 S 的哪个字
    m = difflib.SequenceMatcher(None, A, S, autojunk=False)
    a2s = [None] * len(A)
    for i, j, n in m.get_matching_blocks():
        for d in range(n):
            a2s[i + d] = j + d
    # 每条字幕的结束位置 = 它最后一个对上的字在 S 里的位置；下一条从这里接着
    ends = []
    for k in range(len(subs)):
        js = [a2s[i] for i in range(len(A)) if owner[i] == k and a2s[i] is not None]
        ends.append(max(js) if js else None)
    # 保证单调；一个字都没对上的行（识别成乱码）并进下一行，不吞别人的字
    last = -1
    for k in range(len(ends)):
        if ends[k] is not None and ends[k] <= last:
            ends[k] = None
        elif ends[k] is not None:
            last = ends[k]
    ends[-1] = len(S) - 1
    repl = []
    if a.show:
        for l in Path(a.show).read_text('utf-8-sig').splitlines():
            if '=' in l:
                x, y = l.split('=', 1); repl.append((x.strip(), y.strip()))
    sec = lambda t: sum(float(x) * m for x, m in zip(t.replace(',', '.').split(':'), (3600, 60, 1)))
    out, start, warn, t0, asr_acc = [], 0, [], None, ''
    for k, (tm, asr) in enumerate(subs):
        a0, a1 = (sec(x.strip()) for x in tm.split('-->'))
        t0 = a0 if t0 is None else t0
        asr_acc += asr
        e = ends[k]
        if e is None:
            continue
        s0 = sidx[start]
        s1 = sidx[e] + 1
        while s1 < len(script) and script[s1] in PUNCT_END:  # 紧跟的标点归本行
            s1 += 1
        txt = script[s0:s1].strip().strip(PUNCT_END + ' ')
        start = e + 1
        r = difflib.SequenceMatcher(None, norm_chars(asr_acc)[0], norm_chars(txt)[0]).ratio()
        if r < 0.5:
            warn.append(f'  {tm}  识别：{asr_acc}  →  稿子：{txt}（相似度 {r:.2f}）')
        for x, y in repl:
            txt = txt.replace(x, y)
        txt = txt.replace('"', '').replace('“', '').replace('”', '')
        out.append([t0, a1, txt]); t0, asr_acc = None, ''
    for i in range(len(out) - 1):  # 每行一直显示到下一行开始（间隔不到 1 秒时），免得一闪而过
        if out[i + 1][0] - out[i][1] < 1.0:
            out[i][1] = out[i + 1][0]
    st = lambda t: f'{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(round(t % 1 * 1000)) % 1000:03d}'
    Path(a.out).write_text(''.join(f'{i}\n{st(b)} --> {st(e)}\n{t}\n\n' for i, (b, e, t) in enumerate(out, 1)), 'utf-8')
    print(f'{len(out)} 条 → {a.out}')
    if start < len(S):
        print(f'⚠ 稿子末尾还有 {len(S) - start} 个字没分到字幕里')
    if warn:
        print('⚠ 下面几条对得不好，人工看一下：'); print('\n'.join(warn))


if __name__ == '__main__':
    main()
