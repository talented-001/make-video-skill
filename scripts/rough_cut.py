# -*- coding: utf-8 -*-
"""粗剪现成素材：剪掉口头语（嗯、呃…）、说错重来的半句、过长停顿，并出字幕草稿。2026-11-21 自己写的（没用 talkcraft 的代码，它是非商用许可）。

要先装 sherpa-onnx、numpy 和 SenseVoice 模型（见 README）：
  python rough_cut.py <素材.mp4 或 .wav/.m4a> <输出文件夹> [选项]

第一遍不加 --执行：只出 剪辑点.txt（每一刀剪什么、为什么）、cuts.json、字幕草稿.srt（按剪后的时间）。
确认剪辑点没问题，再加 --执行 出 粗剪.mp4（音频素材出 粗剪.wav）。字幕草稿有错字，烧进视频前要校对。

选项：
  --停顿 0.7      超过这么长的停顿才压（秒）
  --留 0.35       压到多长
  --不剪口头语 / --不剪重说 / --不压停顿
  --宽            口头语用宽词表（加上"啊、那个、就是"单独成段的情况）

判定（宁可漏剪，不能错剪）：
  - 口头语：识别出的字恰好是 嗯/呃/额/唔/呣（--宽 时，"啊/那个/就是/然后"单独成一段也算）。
  - 说错重来：相邻两段，前一段是后一段的开头（或几乎一样），说明说到一半重来了，剪掉前一段。
  - 停顿：两段人声之间的空白超过 --停顿，压到 --留（前后各留一半，不是硬切）。
"""
import argparse, difflib, json, re, subprocess, sys
from pathlib import Path

import numpy as np
import sherpa_onnx

import os
FF = os.environ.get('FFMPEG', 'ffmpeg')    # ffmpeg 不在 PATH 里就设环境变量 FFMPEG=完整路径
FP = os.environ.get('FFPROBE', 'ffprobe')  # 同上，FFPROBE
MODELS = os.environ.get('MV_MODELS', str(Path(__file__).resolve().parent.parent / 'models'))  # 模型文件夹，见 README
SV = os.path.join(MODELS, 'sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17')
VAD = os.path.join(MODELS, 'silero_vad.onnx')
SR = 16000
SAFE = {'嗯', '呃', '额', '唔', '呣', '嗯嗯'}
WIDE = SAFE | {'啊', '那个', '就是', '然后', '哦', '诶'}
PUNCT = '，。！？、,.!?；;：:…'
SPLIT_AFTER = set('的了着过地得在把被和与跟就也都还又再呢吗吧啊是让给对从向到')


def load(path):
    raw = subprocess.run([FF, '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def norm(t):
    return re.sub(r'[\W_]+', '', t).lower()


def recognize(audio):
    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = VAD
    cfg.silero_vad.min_silence_duration = 0.25
    cfg.silero_vad.min_speech_duration = 0.15
    cfg.silero_vad.max_speech_duration = 20
    cfg.sample_rate = SR
    vad = sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=max(60, len(audio) / SR + 10))
    rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(model=SV + r'\model.int8.onnx', tokens=SV + r'\tokens.txt',
                                                         num_threads=4, use_itn=True)
    segs = []

    def drain():
        while not vad.empty():
            st = vad.front.start / SR
            s = np.array(vad.front.samples, np.float32)
            vad.pop()
            x = rec.create_stream(); x.accept_waveform(SR, s); rec.decode_stream(x); r = x.result
            en = st + len(s) / SR
            toks = [(t, st + u) for t, u in zip(r.tokens, r.timestamps)]
            if norm(r.text):
                segs.append({'start': st, 'end': en, 'text': r.text.strip(), 'tokens': toks})

    for i in range(0, len(audio), 512):
        vad.accept_waveform(audio[i:i + 512]); drain()
    vad.flush(); drain()
    return segs


def is_retake(a, b):
    """a 是不是 b 说到一半的废句（b 紧跟在 a 后面）。"""
    a, b = norm(a), norm(b)
    if len(a) < 2 or len(a) > len(b) + 2:
        return False
    head = b[:len(a)]
    return a == head or difflib.SequenceMatcher(None, a, head).ratio() >= 0.75


def find_cuts(segs, total, o):
    cuts = []  # (start, end, kind, text)
    fill = WIDE if o.宽 else SAFE
    for i, s in enumerate(segs):
        n = norm(s['text'])
        if not o.不剪口头语 and n in fill:
            cuts.append((s['start'], s['end'], '口头语', s['text'])); s['cut'] = True; continue
        if not o.不剪重说 and i + 1 < len(segs) and segs[i + 1]['start'] - s['end'] < 4 and is_retake(s['text'], segs[i + 1]['text']):
            h = o.留 / 2  # 剪掉废句后，前后仍各留半个停顿
            prev_end = segs[i - 1]['end'] if i > 0 else 0.0
            nxt = segs[i + 1]['start']
            c0 = prev_end + h if s['start'] - prev_end > h else s['start']
            c1 = nxt - h if nxt - s['end'] > h else nxt - 0.03
            cuts.append((c0, c1, '说错重来', f"{s['text']} → 后面重说：{segs[i + 1]['text']}"))
            s['cut'] = True; continue
        if not o.不剪口头语:  # 段首、段尾的单个口头语
            tk = s['tokens']
            for k, (t, ts) in enumerate(tk):
                if t.strip() in SAFE:
                    nxt = tk[k + 1][1] if k + 1 < len(tk) else s['end']
                    if k == 0:
                        cuts.append((s['start'], max(s['start'], nxt - 0.04), '口头语', f'{t}｜{s["text"]}'))
                    elif k == len(tk) - 1:
                        cuts.append((ts - 0.02, s['end'], '口头语', f'{s["text"]}｜{t}'))
    if not o.不压停顿:
        live = [s for s in segs if not s.get('cut')]
        if live:
            if live[0]['start'] > 0.35:  # 片头留 0.25 秒
                cuts.append((0.0, live[0]['start'] - 0.25, '停顿', f'片头空白 {live[0]["start"]:.1f} 秒'))
            for p, q in zip(live, live[1:]):
                gap = q['start'] - p['end']
                if gap > o.停顿:
                    cuts.append((p['end'] + o.留 / 2, q['start'] - o.留 / 2, '停顿', f'{gap:.1f} 秒'))
            if total - live[-1]['end'] > 0.6:  # 片尾留 0.5 秒
                cuts.append((live[-1]['end'] + 0.5, total, '停顿', f'片尾空白 {total - live[-1]["end"]:.1f} 秒'))
    # 合并重叠
    cuts.sort()
    merged = []
    for c in cuts:
        if merged and c[0] <= merged[-1][1] + 0.02:
            p = merged[-1]
            merged[-1] = (p[0], max(p[1], c[1]), p[2] if p[2] != '停顿' else c[2], p[3] if p[2] != '停顿' else c[3])
        else:
            merged.append(c)
    return merged


def keeps_from(cuts, total):
    keep, t = [], 0.0
    for c0, c1, *_ in cuts:
        if c0 > t + 0.02:
            keep.append((t, c0))
        t = max(t, c1)
    if total > t + 0.02:
        keep.append((t, total))
    return keep


def to_new(t, keep):
    acc = 0.0
    for a, b in keep:
        if t < a:
            return acc
        if t <= b:
            return acc + t - a
        acc += b - a
    return acc


def subtitles(segs, keep, maxlen=14):
    lines = []
    for s in segs:
        if s.get('cut'):
            continue
        # 按标点分句：每句是 [(字, 时间)...]，句尾时间 = 标点的时间或这段结束
        sents, cur = [], []
        for t, ts in s['tokens']:
            if t.strip() == '.' and cur and cur[-1][0][-1:].isdigit():  # 2.5 这种小数点不算句号
                cur.append((t, ts)); continue
            if t.strip() in PUNCT or not t.strip():
                if cur:
                    sents.append((cur, ts)); cur = []
            else:
                cur.append((t, ts))
        if cur:
            sents.append((cur, s['end']))
        for toks, end in sents:
            n = sum(len(norm(t)) or 1 for t, _ in toks)
            k = -(-n // maxlen)  # 太长就平均切成 k 行，不留一两个字的尾巴
            size = -(-len(toks) // k)
            # 切点尽量挪到“的、了、在……”这类字后面（前后 3 个字内找），不把一个词切成两半
            cuts = []
            for c in range(size, len(toks), size):
                best = min((p for p in range(max(1, c - 3), min(len(toks) - 1, c + 3) + 1)
                            if toks[p - 1][0] in SPLIT_AFTER), key=lambda p: abs(p - c), default=c)
                if not cuts or best > cuts[-1]:
                    cuts.append(best)
            edges = [0] + cuts + [len(toks)]
            chunks = [toks[edges[i]:edges[i + 1]] for i in range(len(edges) - 1)]
            for j, ch in enumerate(chunks):
                e = chunks[j + 1][0][1] if j + 1 < len(chunks) else end
                lines.append([ch[0][1], e, ''.join(t for t, _ in ch)])
    out = []
    for a, b, txt in lines:
        if norm(txt) in SAFE:
            continue
        na, nb = to_new(a, keep), to_new(b, keep)
        if nb - na > 0.2:
            out.append((na, nb, txt.strip()))
    return out


def srt_time(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def render(src, keep, out, is_video):
    parts, n = [], len(keep)
    for i, (a, b) in enumerate(keep):
        fade = f',afade=t=in:d=0.01,afade=t=out:st={b - a - 0.01:.3f}:d=0.01'
        if is_video:
            parts.append(f'[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}];')
        parts.append(f'[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS{fade}[a{i}];')
    ins = ''.join((f'[v{i}][a{i}]' if is_video else f'[a{i}]') for i in range(n))
    fc = ''.join(parts) + ins + f'concat=n={n}:v={1 if is_video else 0}:a=1' + ('[v][a]' if is_video else '[a]')
    script = Path(out).with_suffix('.filter.txt')
    script.write_text(fc, 'utf-8')
    cmd = [FF, '-hide_banner', '-y', '-loglevel', 'error', '-i', str(src), '-/filter_complex', str(script)]  # FFmpeg 9 写法
    cmd += (['-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k']
            if is_video else ['-map', '[a]'])
    subprocess.run(cmd + [str(out)], check=True)
    script.unlink()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--执行', action='store_true')
    ap.add_argument('--停顿', type=float, default=0.7)
    ap.add_argument('--留', type=float, default=0.35)
    ap.add_argument('--不剪口头语', action='store_true'); ap.add_argument('--不剪重说', action='store_true')
    ap.add_argument('--不压停顿', action='store_true'); ap.add_argument('--宽', action='store_true')
    o = ap.parse_args()
    src, out = Path(o.src).resolve(), Path(o.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    is_video = bool(subprocess.run([FP, '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=codec_type',
                                    '-of', 'csv=p=0', str(src)], capture_output=True, text=True).stdout.strip())
    total = float(subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(src)],
                                 capture_output=True, text=True).stdout)
    segs = recognize(load(src))
    cuts = find_cuts(segs, total, o)
    keep = keeps_from(cuts, total)
    new_total = sum(b - a for a, b in keep)
    lines = [f'素材：{src.name}  原长 {total:.1f} 秒 → 剪后 {new_total:.1f} 秒（剪掉 {total - new_total:.1f} 秒，{len(cuts)} 刀）', '']
    for c0, c1, kind, txt in cuts:
        lines.append(f'{c0:7.2f} - {c1:7.2f}  剪 {c1 - c0:4.1f} 秒  【{kind}】 {txt}')
    lines += ['', '—— 识别出的原话（带原时间，供核对）——'] + [f"{s['start']:7.2f} {'✂ ' if s.get('cut') else ''}{s['text']}" for s in segs]
    (out / '剪辑点.txt').write_text('\n'.join(lines) + '\n', 'utf-8')
    json.dump({'source': str(src), 'total': total, 'new_total': new_total,
               'cuts': [dict(zip(['start', 'end', 'kind', 'text'], c)) for c in cuts],
               'keep': [{'src_start': a, 'src_end': b} for a, b in keep]},
              open(out / 'cuts.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    subs = subtitles(segs, keep)
    (out / '字幕草稿.srt').write_text(''.join(f'{i}\n{srt_time(a)} --> {srt_time(b)}\n{t}\n\n' for i, (a, b, t) in enumerate(subs, 1)), 'utf-8')
    print('\n'.join(lines[:len(cuts) + 2]))
    print(f'字幕草稿 {len(subs)} 条（有错字，要校对）→ {out / "字幕草稿.srt"}')
    if o.执行:
        dst = out / ('粗剪.mp4' if is_video else '粗剪.wav')
        render(src, keep, dst, is_video)
        print(f'剪好了 → {dst}')


if __name__ == '__main__':
    main()
