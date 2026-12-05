#!/usr/bin/env python3
"""Pixabay 音效：挑好的候选 → 下载清单页 → 下完自动入库。

Pixabay 有 Cloudflare 验证；匿名下载还要过验证码（下载页写着"注册用户不弹验证码"）。
所以 Pixabay 不用脚本抓，只走浏览器：
  - 登录了 Pixabay：Claude 在自带浏览器里直接打开每个音效的下载地址就能下（不弹验证码），
    或用户在自己的浏览器里点清单页的"全部依次下载"；
  - 没登录：用户在清单页逐个点"下载"，每个先过一道验证码。
脚本只负责：记清单、出清单页、按文件名里的编号把下好的文件挪进本机库、写来源和许可、重建索引。
不伪装浏览器、不绕验证、不批量抓取网站。

  python pixabay.py plan <候选.json>     把候选加进 待下载清单.json，生成 待下载清单.html（只列还没入库的）
  python pixabay.py import              从下载文件夹把清单里的文件挪进库
  python pixabay.py import --watch      一直盯着下载文件夹，下来一个入库一个，全部到齐（或超时）就停
  python pixabay.py status              看清单里哪些已入库、哪些还缺

候选.json：[{"id": 382724, "title": "Simple Whoosh", "likes": 2575, "cat": "呼啸 whoosh",
             "href": "/sound-effects/film-special-effects-simple-whoosh-382724/", "cid": false, "ai": false}, ...]
（在自带浏览器打开 Pixabay 搜索页后，读 window.__BOOTSTRAP__.page.results 得到，写法见 SKILL.md）
"""
import argparse, html, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(os.environ.get("SFX_LIB") or Path(__file__).resolve().parents[1] / "素材库") / "音效-Pixabay"
PLAN = ROOT / "待下载清单.json"
PAGE = ROOT / "待下载清单.html"
# 浏览器下载会落在哪：系统"下载"文件夹，另外可用环境变量 SFX_DOWNLOADS 加别的文件夹（多个用 ; 隔开）
SOURCES = [Path(p) for p in os.environ.get("SFX_DOWNLOADS", "").split(";") if p] + [Path.home() / "Downloads"]
SITE = "https://pixabay.com"


def load_plan():
    try:
        return json.loads(PLAN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"note": "", "items": []}


def save_plan(p):
    ROOT.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")


def folder_of(it):
    cat = it["cat"].split(" ", 1)[-1]                    # "呼啸 whoosh" → whoosh
    return ROOT / re.sub(r"[^\w-]+", "-", cat).strip("-")


def in_library(it):
    f = folder_of(it)
    return next(iter(f.glob(f"*-{it['id']}.*")), None) if f.exists() else None


def dl_url(it):
    return f"{SITE}/sound-effects/download/id-{it['id']}.mp3"


def cmd_plan(a):
    cands = json.loads(Path(a.file).read_text(encoding="utf-8"))
    p = load_plan()
    have = {it["id"] for it in p["items"]}
    added = skipped = 0
    for c in cands:
        if c.get("cid") or c.get("ai"):                  # 登记了 YouTube Content ID 的会被平台判版权；AI 生成的不收
            skipped += 1
            continue
        if int(c["id"]) in have:
            continue
        href = c.get("href") or c.get("url", "")
        p["items"].append({"id": int(c["id"]), "title": c["title"], "likes": int(c.get("likes") or 0), "cat": c["cat"],
                           "url": href if href.startswith("http") else SITE + href})
        added += 1
    p["note"] = ("从 Pixabay 挑的：每类按点赞取前几个，排除登记了 YouTube Content ID 的、AI 生成的。"
                 "许可：Pixabay 内容许可，可商用、不用署名，不能原样单独分发。")
    save_plan(p)
    write_page(p)
    print(f"加入 {added} 个，跳过 {skipped} 个（Content ID / AI 生成）。清单页：{PAGE}")


def write_page(p):
    todo = [it for it in p["items"] if not in_library(it)]
    cats = {}
    for it in todo:
        cats.setdefault(it["cat"], []).append(it)
    rows = []
    for c, xs in cats.items():
        rows.append(f"<h2>{html.escape(c)}</h2>")
        for it in xs:
            rows.append(f'<div class=r data-id={it["id"]} data-dl="{dl_url(it)}"><input type=checkbox>'
                        f'<a class=dl href="{dl_url(it)}" target=pxdl>下载</a>'
                        f'<a class=t href="{it["url"]}" target=_blank>{html.escape(it["title"])}</a>'
                        f'<span>♥ {it["likes"]}</span></div>')
    doc = f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Pixabay 待下载</title><style>
body{{font:16px/1.6 "Microsoft YaHei",sans-serif;background:#0f1a2e;color:#e6edf7;margin:0;padding:20px 16px;max-width:760px}}
h1{{font-size:22px}}h2{{color:#7cc4ff;font-size:17px;margin:22px 0 6px}}
.tip{{background:#18263f;border-radius:10px;padding:12px 14px;color:#c9d6e8}}.tip b{{color:#fff}}
.r{{display:flex;gap:10px;align-items:center;padding:6px 10px;border-radius:8px}}.r:hover{{background:#18263f}}
.r .t{{color:#c9d6e8;flex:1}}.r span{{color:#8ea3bf;font-size:13px}}.r input{{width:18px;height:18px}}
.dl{{background:#2b6cb0;color:#fff;border-radius:6px;padding:2px 12px;text-decoration:none;font-size:14px}}
.r.done .t{{color:#6b7f99;text-decoration:line-through}}.r.done .dl{{background:#3a4a63}}
button{{font:inherit;background:#2f855a;color:#fff;border:0;border-radius:8px;padding:8px 16px;cursor:pointer;margin-top:10px}}
#n{{color:#7cc4ff}}</style>
<h1>Pixabay 待下载（{len(todo)} 个，已点 <span id=n>0</span> 个）</h1>
<div class=tip>
<b>先在这个浏览器里登录 Pixabay</b>（免费注册）：登录后点"下载"直接下，不弹验证码；没登录每个都要先过一道验证码。<br>
点蓝色<b>下载</b>就行，所有下载都在同一个标签页里，不会开一堆页面。点名字是打开详情页试听。<br>
已登录可以直接点下面的绿色按钮，每 4 秒下一个。文件留在下载文件夹，不用改名、不用挪：Claude 那边会自动入库。<br>
<button id=all>全部依次下载（需已登录）</button></div>
{''.join(rows) or '<p>都已入库，没有要下的。</p>'}
<script>
const k='pixabay-dl';let s={{}};try{{s=JSON.parse(localStorage.getItem(k)||'{{}}')}}catch(e){{}}
const rows=[...document.querySelectorAll('.r')];
const mark=(r,v)=>{{r.querySelector('input').checked=v;r.classList.toggle('done',v);s[r.dataset.id]=v;
  try{{localStorage.setItem(k,JSON.stringify(s))}}catch(e){{}};document.getElementById('n').textContent=rows.filter(x=>x.classList.contains('done')).length}};
rows.forEach(r=>{{mark(r,!!s[r.dataset.id]);r.querySelector('input').onchange=e=>mark(r,e.target.checked);
  r.querySelector('.dl').addEventListener('click',()=>mark(r,true))}});
document.getElementById('all').onclick=()=>{{
  const left=rows.filter(r=>!r.classList.contains('done'));if(!left.length)return;
  let w=window.open(left[0].dataset.dl,'pxdl');mark(left[0],true);let i=1;
  const t=setInterval(()=>{{if(i>=left.length){{clearInterval(t);return}}
    if(w&&!w.closed)w.location.href=left[i].dataset.dl;else w=window.open(left[i].dataset.dl,'pxdl');mark(left[i],true);i++}},4000)}};
</script>"""
    ROOT.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(doc, encoding="utf-8")


def scan(p, extra):
    """把下载文件夹里属于清单的文件挪进库。返回本次挪进来的个数。"""
    dirs = [d for d in SOURCES + extra if d.exists()]
    files = [f for d in dirs for f in d.iterdir() if f.suffix.lower() in (".mp3", ".wav", ".ogg")]
    moved = 0
    for it in p["items"]:
        hits = [f for f in files if re.search(rf"(^|[-_]){it['id']}( \(\d+\))?\.\w+$", f.name)]
        for hit in hits:
            if not hit.exists():
                continue
            if in_library(it):
                hit.unlink()                              # 已经有了：多下的一份直接删
                continue
            folder = folder_of(it)
            folder.mkdir(parents=True, exist_ok=True)
            shutil.move(str(hit), folder / re.sub(r" \(\d+\)(?=\.)", "", hit.name))   # 去掉重复下载的 "(1)"
            moved += 1
    return moved


def write_credits(p):
    lines = ["# Pixabay 音效", "",
             "许可：Pixabay 内容许可（https://pixabay.com/service/license-summary/）—— 可商用、不用署名；"
             "不能原样单独出售或分发音效文件。挑选时已排除登记了 YouTube Content ID 的和 AI 生成的。", "",
             "| 文件 | 原名 / 类别 | 点赞 | 页面 |", "|---|---|---|---|"]
    for it in p["items"]:
        f = in_library(it)
        if f:
            lines.append(f"| {f.name} | {it['title']} / {it['cat']} | {it['likes']} | {it['url']} |")
    (ROOT / "来源和许可.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def reindex():
    subprocess.run([sys.executable, str(Path(__file__).with_name("sfx.py")), "index"])


def report(p):
    miss = [it for it in p["items"] if not in_library(it)]
    print(f"清单 {len(p['items'])} 个：已入库 {len(p['items']) - len(miss)}，还缺 {len(miss)}")
    for it in miss:
        print(f"  缺：{it['cat']}  {it['title']}  {it['url']}")
    return miss


def cmd_import(a):
    p = load_plan()
    extra = [Path(x) for x in a.src]
    total = scan(p, extra)
    if a.watch:
        deadline = time.time() + a.timeout
        print(f"开始盯着 {', '.join(str(d) for d in SOURCES + extra if d.exists())}（最多 {a.timeout // 60} 分钟）", flush=True)
        while any(not in_library(it) for it in p["items"]) and time.time() < deadline:
            time.sleep(3)
            n = scan(p, extra)
            if n:
                total += n
                left = sum(1 for it in p["items"] if not in_library(it))
                print(f"  入库 {n} 个，累计 {total}，还缺 {left}", flush=True)
    write_credits(p)
    write_page(p)                                         # 清单页只留还缺的
    report(p)
    if total:
        reindex()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    pl = sp.add_parser("plan")
    pl.add_argument("file")
    pl.set_defaults(fn=cmd_plan)
    im = sp.add_parser("import")
    im.add_argument("--from", dest="src", action="append", default=[], help="另外再看这个文件夹")
    im.add_argument("--watch", action="store_true")
    im.add_argument("--timeout", type=int, default=1800, help="watch 最多等几秒（默认 30 分钟）")
    im.set_defaults(fn=cmd_import)
    st = sp.add_parser("status")
    st.set_defaults(fn=lambda a: report(load_plan()))
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
