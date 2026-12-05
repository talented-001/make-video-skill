# -*- coding: utf-8 -*-
"""自动挑配音版本：dub.py 候选 出的每段几个版本里，挑“读对了、又最像本人”的那一版（2026-11-21）。
  - 读对：转回文字和念稿逐字比，相似度低于 --门槛（默认 0.9）的版本不要（漏字、多字、读错）。
  - 最像：剩下的里挑和参考录音音色相似度（ECAPA 声纹）最高的。
挑好的复制成 输出文件夹\\seg_XX.wav，再用 dub.py 全文 ... 输出文件夹 --only 99 拼整篇。

用法（要先装 sherpa-onnx、torch、speechbrain，见 README）：
  python pick_takes.py <念稿.txt> <候选文件夹> <输出文件夹> [--门槛 0.9]
结果写进 输出文件夹\\挑选记录.txt。
"""
import argparse, difflib, glob, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voice_check import load16k, REF, SV, ECAPA  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')


def norm(s):
    s = re.sub(r'[^\w]', '', s).lower()
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('script'); ap.add_argument('cands'); ap.add_argument('out')
    ap.add_argument('--门槛', dest='th', type=float, default=0.9)
    a = ap.parse_args()
    lines = [l.strip() for l in open(a.script, encoding='utf-8-sig') if l.strip()]
    import sherpa_onnx, torch
    from speechbrain.inference.speaker import EncoderClassifier
    rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(model=SV + r'\model.int8.onnx', tokens=SV + r'\tokens.txt', num_threads=4, use_itn=False)
    enc = EncoderClassifier.from_hparams(source=ECAPA, savedir=ECAPA, run_opts={'device': 'cpu'})
    emb = lambda x: torch.nn.functional.normalize(enc.encode_batch(torch.tensor(x).unsqueeze(0)).squeeze(), dim=0)
    ref = emb(load16k(REF))
    os.makedirs(a.out, exist_ok=True)
    log = []
    for n, line in enumerate(lines, 1):
        cands = sorted(glob.glob(os.path.join(a.cands, f'第{n:02d}段-*.wav')))
        if not cands:  # 只重配了部分段时，没出候选的段跳过（2026-11-22）
            continue
        rows = []
        for c in cands:
            x = load16k(c)
            s = rec.create_stream(); s.accept_waveform(16000, x); rec.decode_stream(s)
            # 英文识别不稳，比对时去掉英文字母，只比中文
            r = difflib.SequenceMatcher(None, re.sub('[a-z]', '', norm(s.result.text)), re.sub('[a-z]', '', norm(line))).ratio()
            sim = float(torch.dot(emb(x), ref))
            rows.append((c, r, sim, s.result.text))
        ok = [x for x in rows if x[1] >= a.th] or rows
        best = max(ok, key=lambda x: x[2])
        shutil.copy(best[0], os.path.join(a.out, f'seg_{n:02d}.wav'))
        log.append(f'第{n}段：选 {os.path.basename(best[0])}')
        for c, r, sim, txt in rows:
            log.append(f'   {os.path.basename(c)}  读对 {r:.2f}  音色 {sim:.3f}  {"← 选它" if c == best[0] else ""}')
    open(os.path.join(a.out, '挑选记录.txt'), 'w', encoding='utf-8').write('\n'.join(log) + '\n')
    print('\n'.join(log))


if __name__ == '__main__':
    main()
