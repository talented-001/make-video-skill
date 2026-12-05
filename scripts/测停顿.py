import sys, json, wave
import numpy as np

wav, tj = sys.argv[1], sys.argv[2]
w = wave.open(wav, 'rb')
sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
raw = w.readframes(n)
dt = {2: np.int16, 4: np.int32}[sw]
a = np.frombuffer(raw, dtype=dt).astype(np.float32)
if ch > 1:
    a = a.reshape(-1, ch).mean(axis=1)
a /= np.abs(a).max()
hop = int(sr * 0.01)
frames = len(a) // hop
rms = np.array([np.sqrt(np.mean(a[i*hop:(i+1)*hop] ** 2)) for i in range(frames)])
db = 20 * np.log10(rms + 1e-9)
sil = db < -40
# collect silent runs >= 0.12s
runs = []
i = 0
while i < frames:
    if sil[i]:
        j = i
        while j < frames and sil[j]:
            j += 1
        if (j - i) >= 12:
            runs.append((i / 100, j / 100))
        i = j
    else:
        i += 1
print('sr', sr, 'dur', len(a) / sr)
segs = json.load(open(tj, encoding='utf-8'))
for s in segs:
    inner = [r for r in runs if r[0] > s['start'] + 0.05 and r[1] < s['end'] - 0.05]
    print(s['index'], s['start'], s['end'], ' '.join(f"{r[0]:.2f}-{r[1]:.2f}" for r in inner))
