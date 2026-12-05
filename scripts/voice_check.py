# -*- coding: utf-8 -*-
"""配音体检：对一个或多个配音文件，量三样东西，帮着挑版本（2026-11-21 做总览篇时写的）。
  1. 停顿：句中每一处超过 0.12 秒的空白（位置、长短）。中英文交界处的空隙太大，听着就“卡壳”。
  2. 听写：SenseVoice 转回的文字（英文认不准，只作参考，最后以人耳为准）。
  3. 音色：和用户本人参考录音的相似度（ECAPA 声纹，0～1，越高越像；之前实测本人风格约 0.85～0.88）。

用法（要先装 sherpa-onnx、torch、speechbrain，见 README）：
  python voice_check.py <wav 或文件夹> [更多 wav/文件夹]
"""
import sys, os, glob, subprocess
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, '..', 'assets', 'voice', '参考录音.wav')
FF = os.environ.get('FFMPEG', 'ffmpeg')
MODELS = os.environ.get('MV_MODELS', os.path.join(HERE, '..', 'models'))  # 模型文件夹，见 README
SV = os.path.join(MODELS, 'sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17')
ECAPA = os.path.join(MODELS, 'spkrec-ecapa-voxceleb')


def load16k(p):
    raw = subprocess.run([FF, '-v', 'error', '-i', p, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def pauses(a, sr=16000, min_len=0.12):
    hop = sr // 100
    n = len(a) // hop
    db = np.array([20 * np.log10(np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) + 1e-9) for i in range(n)])
    loud = db > (np.percentile(db, 90) - 30)
    idx = np.where(loud)[0]
    if len(idx) == 0:
        return [], 0
    a0, a1 = idx[0], idx[-1]
    out, i = [], a0
    while i <= a1:
        if not loud[i]:
            j = i
            while j <= a1 and not loud[j]:
                j += 1
            if (j - i) / 100 >= min_len:
                out.append((i / 100, (j - i) / 100))
            i = j
        else:
            i += 1
    return out, (a1 - a0) / 100


def main():
    files = []
    for x in sys.argv[1:]:
        files += sorted(glob.glob(os.path.join(x, '*.wav'))) if os.path.isdir(x) else [x]
    files = [f for f in files if not os.path.basename(f).startswith(('raw_', '_', 'gap'))]
    import sherpa_onnx
    rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(model=SV + r'\model.int8.onnx', tokens=SV + r'\tokens.txt', num_threads=4, use_itn=False)
    enc = None
    try:
        import torch
        from speechbrain.inference.speaker import EncoderClassifier
        enc = EncoderClassifier.from_hparams(source=ECAPA, savedir=ECAPA, run_opts={'device': 'cpu'})
        emb = lambda a: torch.nn.functional.normalize(enc.encode_batch(torch.tensor(a).unsqueeze(0)).squeeze(), dim=0)
        ref = emb(load16k(REF))
    except Exception as e:
        print('（音色相似度没算成：', type(e).__name__, str(e)[:120], '）')
    for f in files:
        a = load16k(f)
        s = rec.create_stream(); s.accept_waveform(16000, a); rec.decode_stream(s)
        ps, speech = pauses(a)
        sim = f'{float(torch.dot(emb(a), ref)):.3f}' if enc else '—'
        print(f'【{os.path.basename(f)}】说话 {speech:.1f} 秒  音色相似度 {sim}')
        print(f'   听到：{s.result.text}')
        print('   停顿：' + ('、'.join(f'{t:.2f}秒处 {d:.2f}' for t, d in ps) if ps else '没有超过 0.12 秒的'))


if __name__ == '__main__':
    main()
