#!/usr/bin/env python3
"""用 CLAP 模型"听"音效：按文字描述搜本机库、按参考声音找相似的、给候选打分。

CLAP 把声音和文字变成同一种向量，越像分数越高（-1～1，音效一般 0.1～0.6）。
它不是人耳：分数只说明"像不像这句描述"，不说明好不好听。思路借鉴 thedomid/sfx-finder（MIT）。

必须用专用环境运行：
  <CLAP 环境的 python> clap_search.py <命令>

  index                                   给本机库所有音效算向量（只算新增/改过的）
  text "<英文描述>" [-n 8] [--license safe|by] [--max 2]   按描述搜本机库
  ref <音频或视频> [--start 7 --dur 1.5] [-n 8]            找和这段声音相似的（可从视频里截一段）
  rank --text "<描述>" <文件或网址>...      给一批候选（本地文件或试听网址）按像不像描述打分
  --json                                  所有命令都能加，给 sfx.py 读
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np  # noqa: E402

MODEL = "laion/larger_clap_general"                    # Apache-2.0，通用声音（含音效）训练
LIB = Path(os.environ.get("SFX_LIB") or Path(__file__).resolve().parents[1] / "素材库")
INDEX = LIB / "音效索引.json"
VEC = LIB / "音效向量.npz"
RATE, MAX_S = 48000, 10.0
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
SAFE = {"CC0", "Mixkit", "Pixabay"}
_m = {}


def model():
    if not _m:
        import torch  # noqa: F401
        from transformers import ClapModel, ClapProcessor
        _m["model"] = ClapModel.from_pretrained(MODEL).eval()
        _m["proc"] = ClapProcessor.from_pretrained(MODEL)
    return _m["model"], _m["proc"]


def decode(path, start=None, dur=None):
    """ffmpeg 解码成 48k 单声道，最多 10 秒（CLAP 的输入长度）。"""
    cmd = [FFMPEG, "-v", "error"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-t", str(dur or MAX_S),
            "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode or not p.stdout:
        raise ValueError(p.stderr.decode("utf-8", "replace")[:200] or "解码为空")
    return np.frombuffer(p.stdout[: len(p.stdout) // 4 * 4], dtype=np.float32).copy()


def fetch_tmp(url, tmpdir):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        data = r.read(20 << 20)
    f = Path(tmpdir) / f"c{abs(hash(url))}{Path(url.split('?')[0]).suffix or '.mp3'}"
    f.write_bytes(data)
    return f


def norm(x):
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    n[n == 0] = 1
    return x / n


def embed_audio(waves, batch=16):
    import torch
    m, p = model()
    out = []
    for i in range(0, len(waves), batch):
        inp = p(audio=waves[i:i + batch], sampling_rate=RATE, return_tensors="pt", padding=True)
        with torch.no_grad():
            e = m.get_audio_features(**inp)
        e = getattr(e, "pooler_output", e)
        out.append(e.cpu().numpy().astype(np.float32))
    return norm(np.concatenate(out))


def embed_text(text):
    import torch
    m, p = model()
    inp = p(text=[text], return_tensors="pt", padding=True)
    with torch.no_grad():
        e = m.get_text_features(**inp)
    e = getattr(e, "pooler_output", e)
    return norm(e.cpu().numpy().astype(np.float32))[0]


def load_vec():
    if not VEC.exists():
        return [], [], np.zeros((0, 512), np.float32)
    z = np.load(VEC, allow_pickle=False)
    return list(z["paths"]), list(z["stamps"]), z["emb"]


def cmd_index(a):
    idx = json.loads(INDEX.read_text(encoding="utf-8"))["files"]
    paths, stamps, emb = load_vec()
    have = {p: (s, emb[i]) for i, (p, s) in enumerate(zip(paths, stamps))}
    todo = [f for f in idx if have.get(f["path"], (None,))[0] != f.get("stamp")]
    print(f"本机库 {len(idx)} 个，要新算 {len(todo)} 个")
    new = {}
    for i in range(0, len(todo), 32):
        chunk, waves = [], []
        for f in todo[i:i + 32]:
            try:
                waves.append(decode(LIB / f["path"]))
                chunk.append(f)
            except Exception as e:
                print(f"  跳过 {f['path']}：{e}")
        if waves:
            for f, e in zip(chunk, embed_audio(waves)):
                new[f["path"]] = (f.get("stamp"), e)
        print(f"  {min(i + 32, len(todo))}/{len(todo)}", flush=True)
    keep = {f["path"] for f in idx}
    merged = {p: v for p, v in have.items() if p in keep}
    merged.update(new)
    ps = sorted(merged)
    np.savez(VEC, paths=np.array(ps), stamps=np.array([str(merged[p][0]) for p in ps]),
             emb=np.stack([merged[p][1] for p in ps]) if ps else np.zeros((0, 512), np.float32))
    print(f"向量库：{VEC}（{len(ps)} 个）")


def lib_rows(scores, paths, a):
    meta = {f["path"]: f for f in json.loads(INDEX.read_text(encoding="utf-8"))["files"]}
    rows = []
    for i in np.argsort(-scores):
        f = meta.get(paths[i])
        if not f:
            continue
        lic = f["license"]
        if not (lic in SAFE or (a.license == "by" and lic.startswith("BY-") and "NC" not in lic)):
            continue
        if a.max and f["dur"] > a.max:
            continue
        rows.append({**f, "clap": round(float(scores[i]), 3)})
        if len(rows) >= a.n:
            break
    return rows


def types_ns(**kw):
    import types
    return types.SimpleNamespace(**kw)


def show(rows, a):
    if a.json:
        print(json.dumps(rows, ensure_ascii=False))
        return
    for r in rows:
        extra = f"♥{r['likes']}" if r.get("likes") else ""
        print("\t".join(x for x in [r.get("key", ""), f"像 {r['clap']}", f"{r.get('dur', '?')}s", r.get("license", ""),
                                     extra, r.get("title", r.get("path", ""))[:60]] if x))


def cmd_text(a):
    paths, _, emb = load_vec()
    if not paths:
        sys.exit("还没有向量库，先跑 index")
    show(lib_rows(emb @ embed_text(a.query), paths, a), a)


def cmd_ref(a):
    paths, _, emb = load_vec()
    if not paths:
        sys.exit("还没有向量库，先跑 index")
    q = embed_audio([decode(a.file, a.start, a.dur)])[0]
    show(lib_rows(emb @ q, paths, a), a)


def cmd_rank(a):
    t = embed_text(a.text)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        waves, ok = [], []
        for s in a.items:
            try:
                f = fetch_tmp(s, tmp) if s.startswith("http") else Path(s)
                waves.append(decode(f))
                ok.append(s)
            except Exception as e:
                rows.append({"item": s, "clap": None, "error": str(e)[:120]})
        if waves:
            for s, e in zip(ok, embed_audio(waves)):
                rows.append({"item": s, "clap": round(float(e @ t), 3)})
    rows.sort(key=lambda r: -(r["clap"] if r["clap"] is not None else -9))
    lib = []
    if a.lib:                                   # 顺便按同一句描述搜本机库，省一次加载模型
        paths, _, emb = load_vec()
        if paths:
            lib = lib_rows(emb @ t, paths, types_ns(n=a.lib, license=a.license, max=a.max))
    if a.json:
        print(json.dumps({"rank": rows, "lib": lib} if a.lib else rows, ensure_ascii=False))
    else:
        for r in rows:
            print(f"像 {r['clap']}\t{r['item']}" + (f"\t失败：{r['error']}" if r.get("error") else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("index").set_defaults(fn=cmd_index)
    t = sp.add_parser("text")
    t.add_argument("query")
    r = sp.add_parser("ref")
    r.add_argument("file")
    r.add_argument("--start", type=float)
    r.add_argument("--dur", type=float)
    for p in (t, r):
        p.add_argument("-n", type=int, default=8)
        p.add_argument("--license", choices=("safe", "by"), default="safe")
        p.add_argument("--max", type=float)
    t.set_defaults(fn=cmd_text)
    r.set_defaults(fn=cmd_ref)
    k = sp.add_parser("rank")
    k.add_argument("--text", required=True)
    k.add_argument("items", nargs="*")
    k.add_argument("--lib", type=int, default=0, help="顺便返回本机库里最像的 N 个")
    k.add_argument("--license", choices=("safe", "by"), default="safe")
    k.add_argument("--max", type=float)
    k.set_defaults(fn=cmd_rank)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
