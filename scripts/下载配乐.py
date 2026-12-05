"""一键下配乐：照 assets/配乐清单.json，从 incompetech.com 官网把作者用的 22 首 Kevin MacLeod 配乐下到本机。

仓库不带音频本身（太大），只带清单和这个脚本。
许可：CC BY 4.0，免费可商用，但**用了哪首，就要把清单里那首的“署名”一行写进视频简介**。

用法：
  python 下载配乐.py                 下到 <工作区>\\素材库\\配乐\\（工作区 = 环境变量 MAKE_VIDEO_HOME，没设就是当前文件夹）
  python 下载配乐.py --到 D:\\配乐     下到别处
  python 下载配乐.py --只看            只列出要下哪些，不下载

已经下好的文件会跳过，中途断了再跑一次就行。
"""
import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
LIST = HERE.parent / "assets" / "配乐清单.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) make-video-skill"}


def fetch(url, out):
    tmp = out.with_suffix(out.suffix + ".part")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 16)
            if not b:
                break
            f.write(b)
    if tmp.stat().st_size < 100_000:          # 一首歌至少几 MB，太小说明下到的是报错页
        tmp.unlink()
        raise RuntimeError("下载到的文件太小，可能网址失效了")
    tmp.replace(out)


def write_license(root, items):
    rows = "\n".join(f"| {x['分类']} | `{x['文件']}` | {x['时长']} | {x['速度BPM']} | {x['情绪']} |" for x in items)
    sigs = "\n".join(f"- {x['署名']}" for x in items)
    (root / "来源和许可.md").write_text(f"""# 配乐库：来源和许可

- 来源：Kevin MacLeod 的曲库 incompetech.com（由 `下载配乐.py` 从官网直链下载）。
- 许可：Creative Commons 署名 4.0（CC BY 4.0）。免费、可以商用，**但必须署名**：用了哪首，就把下面那首的署名一行写进视频简介（或片尾字幕）。
- 许可原文：http://creativecommons.org/licenses/by/4.0/ ；作者的许可说明：https://incompetech.com/music/royalty-free/licenses/

| 分类 | 文件 | 时长 | 速度 | 情绪（原标签） |
|---|---|---|---|---|
{rows}

## 署名（照抄）

{sigs}
""", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="一键下配乐")
    ap.add_argument("--到", dest="to", help="下到哪个文件夹")
    ap.add_argument("--只看", dest="dry", action="store_true", help="只列出，不下载")
    a = ap.parse_args()

    items = json.loads(LIST.read_text(encoding="utf-8"))
    root = Path(a.to) if a.to else Path(os.environ.get("MAKE_VIDEO_HOME") or Path.cwd()) / "素材库" / "配乐"
    print(f"清单 {len(items)} 首 → {root}")
    ok = skip = bad = 0
    for i, x in enumerate(items, 1):
        out = root / x["文件"]
        if out.exists() and out.stat().st_size > 100_000:
            skip += 1
            continue
        print(f"[{i}/{len(items)}] {x['分类']} / {x['曲名']}（{x['时长']}）", flush=True)
        if a.dry:
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        for n in range(3):
            try:
                fetch(x["来源"], out)
                ok += 1
                break
            except Exception as e:
                if n == 2:
                    bad += 1
                    print(f"   ✘ 失败：{e}  网址 {x['来源']}")
                else:
                    time.sleep(2)
    if not a.dry:
        root.mkdir(parents=True, exist_ok=True)
        (root / "配乐清单.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        write_license(root, items)
    print(f"完成：新下 {ok} 首，已有跳过 {skip} 首，失败 {bad} 首。署名清单在 {root / '来源和许可.md'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
