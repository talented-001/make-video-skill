#!/usr/bin/env python3
"""sfx-pick：给视频动作找真实音效（本机库 / Mixkit / Freesound / Openverse）。

只用 Python 自带库；analyze / prep / place / get 需要 ffmpeg、ffprobe（在 PATH 里，或设环境变量 FFMPEG / FFPROBE）。
AI 听不见，就用下载量、评分人数、上传者描述和测量数据代替"听"。

  sfx.py search "<英文关键词>" [--src local,mixkit,freesound,openverse] [--license safe|by] [--max 1.5] [-n 6]
  sfx.py get <key>... --to <项目音效目录>       key: fs:123 / mk:1489 / ov:<id> / lo:<编号>
  sfx.py analyze <音频>...                       起音点、最响点、尾音、峰值、响度、高频占比
  sfx.py prep <输入> <输出.wav> [--max 0.8] [--fade 0.08] [--peak -3]
  sfx.py place <cues.json> [--fps 30] [--mix 音效轨.wav --length 20]
  sfx.py listen <音频>... --out 连听.mp3          候选拼成"嘀一声换下一个"的 mp3（峰值统一）
  sfx.py audition [--out 试听.html]              把上次搜索做成本地试听页
  sfx.py index                                   重建本机音效库索引
"""
import argparse, array, hashlib, html, json, math, os, re, shutil, subprocess, sys, time
import threading, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

LIB = Path(os.environ.get("SFX_LIB") or Path(__file__).resolve().parents[1] / "素材库")   # 本机音效库：默认是本 skill 自带的 素材库，用环境变量 SFX_LIB 可换
DL = LIB / "音效-下载"                    # 下载缓存 = 本机库的一部分
LIB_MANIFEST = DL / "音效清单.json"
INDEX = LIB / "音效索引.json"
LAST = DL / ".上次搜索.json"
LIB_LOCK = threading.Lock()
CLAP_PY = os.environ.get("SFX_CLAP_PYTHON", sys.executable)   # CLAP 语义打分的专用环境（装了 torch + transformers 的 python）
LOCAL_DIRS = {"音效-CC0": "CC0", "音效-Mixkit": "Mixkit", "音效-Pixabay": "Pixabay", "音效-下载": None}
AUDIO_EXT = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE") or shutil.which("ffprobe") or "ffprobe"

# 许可：safe = 可商用且不用署名；by = 再加上要署名的 CC BY。BY-NC / Sampling+ / 未知 一律不要。
# Pixabay 内容许可也可商用免署名；只收没登记 YouTube Content ID 的（登记过的可能被平台判版权）。
SAFE = {"CC0", "Mixkit", "Pixabay"}


def ok_license(lic, policy):
    # BY 只认 "BY" 或 "BY-4.0" 这种带版本号的；"BY-NC"、"BY-SA" 等都不算（自检抓到过 startswith 的漏洞）
    return lic in SAFE or (policy == "by" and re.fullmatch(r"BY(-[\d.]+)?", lic or "") is not None)


# ---------------------------------------------------------------- 网络

def fetch(url, timeout=40, tries=3, limit=40 << 20):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                data = r.read(limit + 1)
                if len(data) > limit:
                    raise ValueError("文件超过 40MB，太长了，不像单个音效")
                return data, r.geturl(), r.headers.get_content_type()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404) or n == tries - 1:
                raise
        except Exception:
            if n == tries - 1:
                raise
        time.sleep(1 + n)


def page(url):
    return fetch(url)[0].decode("utf-8", "replace")


# ---------------------------------------------------------------- 各来源搜索
# 每条结果统一成：key source title dur author license downloads rating votes desc tags preview page

def fs_search(q, a):
    lic = '"Creative Commons 0"' if a.license == "safe" else '("Creative Commons 0" OR "Attribution")'
    f = f"license:{lic} duration:[{a.min} TO {a.max if a.max else '*'}]"
    urls = [f"https://freesound.org/search/?{urllib.parse.urlencode({'q': q, 'f': f, 's': 'Automatic by relevance', 'page': p})}"
            for p in range(1, a.pages + 1)]
    with ThreadPoolExecutor(len(urls)) as ex:
        htmls = list(ex.map(page, urls))
    rows, seen = [], set()
    for blk in (b for h in htmls for b in h.split('class="bw-search__result"')[1:]):
        g = lambda k: (re.search(rf'data-{k}="([^"]*)"', blk) or [None, ""])[1]
        sid = g("sound-id")
        if not sid or sid in seen:
            continue
        seen.add(sid)
        lab = (re.search(r'title="License: ([^"]+)"', blk) or [None, "?"])[1]
        licmap = {"Creative Commons 0": "CC0", "Attribution": "BY", "Attribution NonCommercial": "BY-NC"}
        rt = re.search(r'aria-label="Average rating of ([\d.]+)"', blk)
        rn = re.search(r'bw-rating__count[^>]*>\((\d+)\)', blk)
        desc = re.search(r'<div class="max-h-60px[^"]*"[^>]*>\s*(.*?)\s*</div>', blk, re.S)
        mp3 = g("mp3").replace("-lq.mp3", "-hq.mp3")
        rows.append({"key": f"fs:{sid}", "source": "Freesound", "title": html.unescape(g("title")),
                     "dur": round(float(g("duration") or 0), 2), "author": g("username"),
                     "license": licmap.get(lab, lab), "downloads": int(g("num-downloads") or 0),
                     "rating": float(rt[1]) if rt else None, "votes": int(rn[1]) if rn else 0,
                     "desc": html.unescape(re.sub(r"<[^>]+>|\s+", " ", desc[1])).strip()[:120] if desc else "",
                     "tags": "", "preview": mp3, "page": f"https://freesound.org/s/{sid}/"})
    # 先按相关度取 pages 页，再按下载量重排（直接让网站按下载量排，会冒出只沾了一个标签的不相关热门声）
    rows = [r for r in rows if ok_license(r["license"], a.license) and (not a.max or r["dur"] <= a.max) and r["dur"] >= a.min]
    sort = getattr(a, "sort", "downloads")
    if sort == "downloads":
        rows.sort(key=lambda r: -r["downloads"])
    elif sort == "rating":      # 评分人数少的平均分不可信：人数不到 10 的往后排
        rows.sort(key=lambda r: (r["votes"] < 10, -(r["rating"] or 0), -r["votes"]))
    elif sort == "short":
        rows.sort(key=lambda r: r["dur"])
    return rows                 # relevance：保持网站相关度顺序


def mk_search(q, a):
    slug = urllib.parse.quote(q.strip().lower().replace(" ", "-"))
    tried, rows, seen = [], [], set()
    for url in (f"https://mixkit.co/free-sound-effects/discover/{urllib.parse.quote(q.strip())}/",
                f"https://mixkit.co/free-sound-effects/{slug}/"):
        try:
            h = page(url)
        except Exception as e:
            tried.append(f"{url} {e}")
            continue
        for blk in h.split('class="item-grid-card ')[1:]:
            mid = (re.search(r'data-audio-player-item-id-value="(\d+)"', blk) or [None, None])[1]
            if not mid or mid in seen:
                continue
            seen.add(mid)
            title = html.unescape((re.search(r'item-grid-card__title">\s*([^<]+?)\s*<', blk) or [None, ""])[1])
            t = (re.search(r'data-test-id="duration">\s*(\d+):(\d+)', blk))
            dur = int(t[1]) * 60 + int(t[2]) if t else 0
            tags = ", ".join(html.unescape(x) for x in re.findall(r'class="meta-links__link"[^>]*>([^<]+)</a>', blk))
            rows.append({"key": f"mk:{mid}", "source": "Mixkit", "title": title, "dur": dur, "author": "Mixkit",
                         "license": "Mixkit", "downloads": None, "rating": None, "votes": 0, "desc": "",
                         "tags": tags, "preview": f"https://assets.mixkit.co/active_storage/sfx/{mid}/{mid}-preview.mp3",
                         "page": f"https://mixkit.co/free-sound-effects/{slug}/", "file_url":
                         f"https://assets.mixkit.co/active_storage/sfx/{mid}/{mid}.wav"})
        if rows:
            break
    # Mixkit 页面时长只到整秒，0:01 可能是 0.3 秒；按 max 过滤时放宽 1 秒，下载后再量真实时长
    return [r for r in rows if not a.max or r["dur"] <= a.max + 1]


def ov_search(q, a):
    lic = "cc0" if a.license == "safe" else "cc0,by"
    url = "https://api.openverse.org/v1/audio/?" + urllib.parse.urlencode({"q": q, "license": lic, "page_size": 20})
    d = json.loads(page(url))
    rows = []
    for r in d.get("results", []):
        lv = r.get("license", "")
        licv = "CC0" if lv == "cc0" else f"BY-{r.get('license_version')}" if lv == "by" else lv.upper()
        dur = round((r.get("duration") or 0) / 1000, 2)
        if not ok_license(licv, a.license) or (a.max and dur > a.max) or dur < a.min:
            continue
        rows.append({"key": f"ov:{r['id']}", "source": f"Openverse/{r.get('source')}", "title": r.get("title") or "",
                     "dur": dur, "author": r.get("creator") or "", "license": licv, "downloads": None,
                     "rating": None, "votes": 0, "desc": "", "tags": ", ".join(t["name"] for t in (r.get("tags") or [])[:6]),
                     "preview": r.get("url"), "page": r.get("foreign_landing_url"), "file_url": r.get("url"),
                     "license_url": r.get("license_url"), "attribution": r.get("attribution")})
    return rows


def lo_search(q, a):
    idx = load_json(INDEX, None)
    if idx is None:
        idx = build_index(quiet=True)
    words = [w for w in re.split(r"[\s,，]+", q.lower()) if w]
    rows = []
    for r in idx["files"]:
        hay = (r["path"] + " " + r.get("title", "") + " " + r.get("tags", "")).lower()
        score = sum(w in hay for w in words)
        if not score or not ok_license(r["license"], a.license) or (a.max and r["dur"] > a.max) or r["dur"] < a.min:
            continue
        rows.append({**r, "score": score})
    # 先按命中词数，再按点赞数（Pixabay 有），再按时长；然后在各个音效包之间轮流取，
    # 免得 6 条结果全是 click_001～click_006 这种同一包里几乎一样的声音
    rows.sort(key=lambda r: (-r["score"], -(r.get("likes") or 0), r["dur"]))
    groups = {}
    for r in rows:
        groups.setdefault((r["score"], r["path"].split("/")[1] if "/" in r["path"] else ""), []).append(r)
    out = []
    for sc in sorted({k[0] for k in groups}, reverse=True):
        lists = [v for k, v in groups.items() if k[0] == sc]
        while any(lists):
            for v in lists:
                if v:
                    out.append(v.pop(0))
    return out


SOURCES = {"local": lo_search, "mixkit": mk_search, "freesound": fs_search, "openverse": ov_search}


def search(a):
    srcs = [s.strip() for s in a.src.split(",") if s.strip()]
    out, errors = {}, {}
    keep = a.n * 2 if a.describe else a.n      # 要用 CLAP 重排时多拿一倍候选
    for s in srcs:
        try:
            out[s] = SOURCES[s](a.query, a)[:keep]
        except Exception as e:
            errors[s] = repr(e)[:160]
    # Freesound 连不上时自动用 Openverse 兜底（它大部分声音也来自 Freesound）
    if "freesound" in errors and "openverse" not in srcs:
        try:
            out["openverse"] = ov_search(a.query, a)[:keep]
            errors["freesound"] += "  → 已改用 Openverse"
        except Exception as e:
            errors["openverse"] = repr(e)[:160]
    if a.describe:
        try:
            clap_rerank(out, a)
        except Exception as e:
            errors["clap"] = repr(e)[:200]
        for s in out:
            out[s] = out[s][: a.n]
    last = load_json(LAST, {})
    last[a.query] = {"time": now(), "license": a.license, "rows": [r for v in out.values() for r in v]}
    save_json(LAST, last)
    if a.json:
        print(json.dumps({"query": a.query, "results": out, "errors": errors}, ensure_ascii=False, indent=1))
        return
    for s, rows in out.items():
        print(f"\n== {s}（{len(rows)} 条）")
        for r in rows:
            pop = ""
            if r.get("downloads") is not None:
                pop = f"↓{r['downloads']} ★{r['rating'] if r['rating'] is not None else '-'}({r['votes']})"
            elif r.get("likes"):
                pop = f"♥{r['likes']}"
            extra = r.get("desc") or r.get("tags") or r.get("path", "")
            sim = f"像 {r['clap']}" if r.get("clap") is not None else ""
            print("\t".join(x for x in [r["key"], sim, f"{r['dur']}s", r["license"], pop, r["title"][:50], extra[:100],
                                         r.get("preview", "") if a.urls else ""] if x))
        if not rows:
            print("(没有)")
    for s, e in errors.items():
        print(f"\n!! {s} 出错：{e}")


def clap_run(*args):
    if not Path(CLAP_PY).exists():
        raise RuntimeError(f"没有 CLAP 环境 {CLAP_PY}")
    p = subprocess.run([CLAP_PY, str(Path(__file__).with_name("clap_search.py")), "--json", *args],
                       capture_output=True, text=True, encoding="utf-8")
    if p.returncode:
        raise RuntimeError(p.stderr[-300:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def clap_rerank(out, a):
    """--describe：本机库再加 CLAP 按描述搜出的；所有候选（本机文件 / 网上试听版）按"像不像描述"打分重排。"""
    items = {}
    for rows in out.values():
        for r in rows:
            items[r["key"]] = str(LIB / r["path"]) if r["key"].startswith("lo:") else r.get("preview")
    items = {k: v for k, v in items.items() if v}
    res = clap_run("rank", "--text", a.describe, "--lib", str(a.n if "local" in out else 0), "--license", a.license,
                   *(["--max", str(a.max)] if a.max else []), *items.values())
    if isinstance(res, list):
        res = {"rank": res, "lib": []}
    scores = {x["item"]: x["clap"] for x in res["rank"]}
    if "local" in out:                             # 本机库再加上"按描述最像"的（文件名里没这个词也能找到）
        have = {r["key"] for r in out["local"]}
        for r in res["lib"]:
            if r["key"] not in have:
                out["local"].append(r)
                items[r["key"]] = str(LIB / r["path"])
                scores[items[r["key"]]] = r["clap"]
    for rows in out.values():
        for r in rows:
            r["clap"] = scores.get(items.get(r["key"]))
        rows.sort(key=lambda r: -(r["clap"] if r.get("clap") is not None else -9))


# ---------------------------------------------------------------- 详情与下载

def fs_detail(sid):
    h, final, _ = fetch(f"https://freesound.org/s/{sid}/")
    h = h.decode("utf-8", "replace")
    m = re.search(rf"/people/([^/]+)/sounds/{sid}/", urllib.parse.urlparse(final).path)
    lics = set(re.findall(r'href="(https?://(?:www\.)?creativecommons\.org/[^"]+)"', h))
    if len(lics) != 1:
        raise ValueError(f"fs:{sid} 详情页许可找不到或不唯一：{lics}")
    lu = lics.pop()
    p = urllib.parse.urlparse(lu).path.rstrip("/")
    if p == "/publicdomain/zero/1.0":
        lic = "CC0"
    elif re.fullmatch(r"/licenses/by/[\d.]+", p):
        lic = "BY-" + p.split("/")[-1]
    else:
        lic = "NC/其他:" + p
    mp3 = re.search(rf'data-sound-id="{sid}"[^>]*?data-mp3="([^"]+)"|data-mp3="([^"]+)"[^>]*?data-sound-id="{sid}"', h, re.S)
    mp3 = (mp3[1] or mp3[2]) if mp3 else None
    if not mp3:
        mp3 = (re.search(rf'https://cdn\.freesound\.org/previews/\d+/{sid}_\d+-[lh]q\.mp3', h) or [None])[0]
    if not mp3:
        raise ValueError(f"fs:{sid} 找不到试听文件地址")
    title = html.unescape((re.search(r'<meta property="og:title" content="([^"]*)"', h) or [None, f"fs{sid}"])[1])
    if m:
        title = re.sub(rf"\s+by\s+{re.escape(urllib.parse.unquote(m[1]))}\s*$", "", title)
    desc = html.unescape((re.search(r'<meta name="twitter:description" content="([^"]*)"', h) or [None, ""])[1])
    return {"key": f"fs:{sid}", "source": "Freesound", "title": title, "author": urllib.parse.unquote(m[1]) if m else "?",
            "license": lic, "license_url": lu, "desc": desc[:200], "page": final,
            "file_url": mp3.replace("-lq.mp3", "-hq.mp3"), "file_kind": "Freesound 试听版 MP3（非原始文件）"}


def resolve(key, policy):
    """返回 (记录, 本机文件路径)。下载的文件进 素材库\\音效-下载\\<来源>\\。"""
    src, _, ref = key.partition(":")
    if src == "lo":
        idx = load_json(INDEX, None) or build_index(quiet=True)
        r = next((x for x in idx["files"] if x["key"] == key), None)
        if not r:
            raise ValueError(f"{key} 不在本机索引里，先跑 index")
        if not ok_license(r["license"], policy):
            raise ValueError(f"{key} 许可 {r['license']} 不符合 --license {policy}")
        return r, LIB / r["path"]
    lib = load_json(LIB_MANIFEST, {"assets": []})
    have = next((x for x in lib["assets"] if x["key"] == key), None)
    if src == "fs":
        rec = fs_detail(ref)                       # 每次都回详情页重新核对许可，不信缓存
    elif src in ("mk", "ov"):
        cached = next((r for q in load_json(LAST, {}).values() for r in q["rows"] if r["key"] == key), None) or have
        if not cached:
            raise ValueError(f"{key} 没有搜索记录，先 search 再 get")
        rec = dict(cached)
        if src == "mk":
            rec.update(license="Mixkit", license_url="https://mixkit.co/license/#sfxFree",
                       file_url=f"https://assets.mixkit.co/active_storage/sfx/{ref}/{ref}.wav", file_kind="Mixkit 原始 WAV")
        else:
            rec["file_kind"] = "Openverse 指向的文件"
    else:
        raise ValueError(f"不认识的编号 {key}")
    if not ok_license(rec["license"], policy):
        raise ValueError(f"{key} 实际许可是 {rec['license']}，不符合 --license {policy}（BY 要加 --license by，NC 一律不用）")
    if have and (LIB / have["lib_file"]).exists():
        return {**have, **{k: rec[k] for k in ("license", "license_url") if k in rec}}, LIB / have["lib_file"]
    url = rec["file_url"]
    ext = Path(urllib.parse.urlparse(url).path).suffix.lower() or ".mp3"
    slug = re.sub(r"[^\w]+", "-", rec.get("title", ""), flags=re.A).strip("-")[:40]
    dst = DL / {"fs": "freesound", "mk": "mixkit", "ov": "openverse"}[src] / f"{src}-{ref[:12]}{'-' + slug if slug else ''}{ext}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    data, final, mime = fetch(url, timeout=300)
    if mime.startswith("text/"):
        raise ValueError(f"{key} 下下来的是网页不是音频（{mime}）")
    tmp = dst.with_suffix(dst.suffix + ".part")
    tmp.write_bytes(data)
    try:
        info = analyze_file(tmp)                   # 能解码才收
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(dst)
    rec.update({"lib_file": dst.relative_to(LIB).as_posix(), "sha256": hashlib.sha256(data).hexdigest(),
                "downloaded": now(), "analysis": info, "dur": info["duration"]})
    with LIB_LOCK:                                # get 是多线程下载：加锁后重新读再写，否则后写的会覆盖先写的记录
        lib = load_json(LIB_MANIFEST, {"assets": []})
        lib["assets"] = [x for x in lib["assets"] if x["key"] != key] + [rec]
        save_json(LIB_MANIFEST, lib)
    return rec, dst


def get(a):
    to = Path(a.to)
    to.mkdir(parents=True, exist_ok=True)
    man_p = to / "音效清单.json"
    man = load_json(man_p, {"assets": []})
    keys = list(dict.fromkeys(a.keys))

    def one(k):
        try:
            return k, *resolve(k, a.license), None
        except Exception as e:
            return k, None, None, repr(e)[:200]

    fails = 0
    with ThreadPoolExecutor(4) as ex:            # Freesound 单连接限速，并发下载
        for k, rec, path, err in ex.map(one, keys):
            if err:
                fails += 1
                print(f"失败 {k}：{err}")
                continue
            name = re.sub(r'[<>:"/\\|?*]', "-", path.name if k.startswith("lo:") else path.name)
            out = to / name
            if not out.exists():
                shutil.copy2(path, out)
            info = rec.get("analysis") or analyze_file(out)
            row = {"key": k, "file": name, "title": rec.get("title"), "source": rec.get("source"),
                   "author": rec.get("author"), "license": rec["license"], "license_url": rec.get("license_url"),
                   "page": rec.get("page"), "file_kind": rec.get("file_kind", "本机库"), "analysis": info, "changes": []}
            man["assets"] = [x for x in man["assets"] if x["key"] != k] + [row]
            print(f"{name}\t{info['duration']}s\t起音 {info['onset']}s 最响 {info['peak_t']}s\t{rec['license']}"
                  + ("\t要署名" if rec["license"].startswith("BY") else ""))
    save_json(man_p, man)
    write_credits(to, man["assets"])
    print(f"\n清单：{man_p}\n署名：{to / '音效署名.md'}")
    return 1 if fails else 0


def write_credits(to, rows):
    lines = ["# 音效来源与署名", "", f"生成时间：{now()}。随项目保存。", "",
             "- CC0、Mixkit：可商用、不用署名（这里只做记录）。",
             "- **BY（CC BY）：发布时必须在视频简介或片尾写上下面的署名行。**", ""]
    by = [r for r in rows if r["license"].startswith("BY")]
    if by:
        lines += ["## 需要署名（复制到简介）", ""]
        lines += [f"- \"{r['title']}\" by {r['author']}（{r['page']}），{r['license'].replace('BY-', 'CC BY ')}" for r in by]
        lines.append("")
    lines += ["## 全部音效", "", "| 文件 | 原名 | 来源 | 作者 | 许可 | 文件类型 | 改动 |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        cell = lambda x: str(x or "").replace("|", "/")
        lines.append(f"| {cell(r['file'])} | {cell(r['title'])} | {cell(r.get('page') or r.get('source'))} | {cell(r.get('author'))} | "
                     f"{cell(r['license'])} | {cell(r.get('file_kind'))} | {cell('；'.join(r.get('changes', [])) or '无')} |")
    (Path(to) / "音效署名.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- 测量

def analyze_file(path, rate=48000, win=0.01):
    """解码成单声道测：时长、峰值、响度、起音点（比最响处低 30dB 的第一个位置）、最响点、尾音结束（低 40dB）。"""
    p = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", str(rate),
                        "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1"], capture_output=True)
    if p.returncode or not p.stdout:
        raise ValueError(f"解码失败：{p.stderr.decode('utf-8', 'replace')[:200]}")
    v = array.array("f")
    v.frombytes(p.stdout[: len(p.stdout) // 4 * 4])
    n, step = len(v), int(rate * win)
    rms = [math.sqrt(sum(x * x for x in v[i:i + step]) / max(1, len(v[i:i + step]))) for i in range(0, n, step)]
    peak = max(abs(x) for x in v) if n else 0
    if not peak:
        raise ValueError("全是静音")
    top = max(rms)
    pk = rms.index(top)
    onset = next(i for i, e in enumerate(rms) if e >= top * 10 ** (-30 / 20))
    tail = max(i for i, e in enumerate(rms) if e >= top * 10 ** (-40 / 20))
    total = math.sqrt(sum(x * x for x in v) / n)
    r3 = lambda x: round(x, 3)
    return {"duration": r3(n / rate), "peak_db": r3(20 * math.log10(peak)), "rms_db": r3(20 * math.log10(total)),
            "onset": r3(onset * win), "peak_t": r3((pk + 0.5) * win), "tail_end": r3(min(n / rate, (tail + 1) * win)),
            "attack": r3((pk - onset) * win), "hf_db": hf_share(path, total)}


def hf_share(path, total):
    """5kHz 以上的能量占整体多少（dB）。越接近 0 越亮：纸张沙沙、白噪声转场、尖锐提示音都偏高；低沉的撞击、闷响很低。只是数字，不等于听感。"""
    p = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "48000",
                        "-af", "highpass=f=5000:poles=2,highpass=f=5000:poles=2", "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1"],
                       capture_output=True)
    v = array.array("f")
    v.frombytes(p.stdout[: len(p.stdout) // 4 * 4])
    if not v or not total:
        return None
    hf = math.sqrt(sum(x * x for x in v) / len(v))
    return round(20 * math.log10(max(hf, 1e-9) / total), 1)


def harsh_note(i):
    h = i.get("hf_db")
    return "" if h is None else f"高频 {h}dB" + ("（高频多：亮、沙沙或刺，挑柔和的就避开）" if h > -6 else "")


def analyze(a):
    for f in a.files:
        try:
            i = analyze_file(f)
            print(f"{Path(f).name}\t时长 {i['duration']}s\t起音 {i['onset']}s\t最响 {i['peak_t']}s（起音后 {i['attack']}s）"
                  f"\t尾音到 {i['tail_end']}s\t峰值 {i['peak_db']}dB\t平均 {i['rms_db']}dB\t{harsh_note(i)}")
        except Exception as e:
            print(f"{f}\t失败：{e}")


def listen(a):
    """把候选拼成一个 mp3：嘀一声 → 候选 1 → 嘀 → 候选 2 …（用户在 Claude 里点 wav 听不到，统一给 mp3）。"""
    files = [Path(f) for f in a.files]
    if a.blind:
        # 盲听（AB 盲测：不让名字和来源影响判断）：打乱顺序，答案写进旁边的文件，屏幕上不显示
        import random
        random.shuffle(files)
    # 每个候选：嘀（0.12s）→ 静 0.35s → 候选 → 静 gap 秒
    args = [FFMPEG, "-v", "error", "-y"]
    fl, parts = [], []
    for j, f in enumerate(files):
        args += ["-f", "lavfi", "-t", "0.12", "-i", "sine=frequency=1200:sample_rate=48000",
                 "-f", "lavfi", "-t", str(0.35 + a.gap), "-i", "anullsrc=r=48000:cl=stereo", "-i", str(f)]
        b, s, x = 3 * j, 3 * j + 1, 3 * j + 2
        fl.append(f"[{b}:a]volume=-18dB,aformat=sample_rates=48000:channel_layouts=stereo[b{j}]")
        fl.append(f"[{s}:a]asplit=2[g{j}][h{j}0];[h{j}0]atrim=0:{a.gap},asetpts=PTS-STARTPTS[h{j}];"
                  f"[g{j}]atrim=0:0.35,asetpts=PTS-STARTPTS[g{j}x]")
        # 每个候选峰值统一到 -3dB：公平比较（不然响的那个总显得"好"），也防止原文件本身超 0dB 爆音
        gain = -3 - analyze_file(f)["peak_db"] + a.db
        fl.append(f"[{x}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={gain:.2f}dB[s{j}]")
        parts += [f"[b{j}]", f"[g{j}x]", f"[s{j}]", f"[h{j}]"]
    fl.append("".join(parts) + f"concat=n={len(parts)}:v=0:a=1,alimiter=limit=0.9:level=disabled[out]")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(args + ["-filter_complex", ";".join(fl), "-map", "[out]", "-c:a", "libmp3lame", "-q:a", "2", str(out)], check=True)
    if a.blind:
        ans = out.with_name(out.stem + "-答案.txt")
        ans.write_text("\n".join(f"第 {j} 个：{f}" for j, f in enumerate(files, 1)) + "\n", encoding="utf-8")
        print(f"盲听：{len(files)} 个候选已打乱。答案在 {ans}，用户选完再看。")
    else:
        for j, f in enumerate(files, 1):
            print(f"第 {j} 个：{f.name}")
    print(out)


def prep(a):
    """剪掉开头空白、截短、尾巴淡出、把峰值调到 --peak dB，输出 48k WAV。"""
    i = analyze_file(a.src)
    start = max(0.0, i["onset"] - 0.005) if not a.keep_head else 0.0
    end = min(i["duration"], i["tail_end"] + 0.02)
    if a.max:
        end = min(end, start + a.max)
    length = end - start
    fade = min(a.fade, length / 2)
    af = f"atrim={start:.3f}:{end:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.003,afade=t=out:st={length - fade:.3f}:d={fade:.3f}"
    Path(a.dst).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(a.dst).with_suffix(".剪.wav")
    # 先剪再量峰值：截短后最响的部分可能被剪掉了，按原文件峰值算音量会偏小
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", a.src, "-af", af, "-ar", "48000", "-c:a", "pcm_f32le", str(tmp)], check=True)
    gain = a.peak - analyze_file(tmp)["peak_db"]
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(tmp), "-af", f"volume={gain:.2f}dB", "-c:a", "pcm_s16le", a.dst], check=True)
    tmp.unlink(missing_ok=True)
    j = analyze_file(a.dst)
    note = f"剪 {start:.3f}–{end:.3f}s，尾部淡出 {fade:.2f}s，音量 {gain:+.1f}dB"
    print(f"{a.dst}\t{note}\t新时长 {j['duration']}s 起音 {j['onset']}s 最响 {j['peak_t']}s")
    # 如果原文件在某个项目的音效清单里，顺手记下改动（署名表要求写清改动）
    man_p = Path(a.src).parent / "音效清单.json"
    if man_p.exists():
        man = load_json(man_p, {"assets": []})
        for r in man["assets"]:
            if r["file"] == Path(a.src).name:
                r.setdefault("changes", []).append(f"{Path(a.dst).name}：{note}")
        save_json(man_p, man)
        write_credits(man_p.parent, man["assets"])


# ---------------------------------------------------------------- 卡点

# 各类音效的起步音量（峰值 dBFS）。来自 claude-video-edit 的实测（用户耳朵调过：-32 听不见、-28 合适）
# 和 earshot 的研究（撞击最响、界面声比音乐峰值低 10～15dB、whoosh 垫在画面下）。只是起点，用户的耳朵说了算。
KIND_PEAK = {"click": -28, "ui": -28, "pop": -28, "typing": -30, "whoosh": -30, "swoosh": -30, "notify": -26,
             "ding": -26, "success": -26, "shutter": -28, "page": -30, "impact": -22, "riser": -28, "other": -28}
# 各类声音"太长"的界线（秒，起音到尾音）。earshot：界面声 ≤0.15s、pop 0.19～0.41s、提示音 ≤0.5s；这里放宽一点只做提醒
KIND_MAXLEN = {"click": 0.3, "ui": 0.3, "pop": 0.5, "typing": 0.25, "notify": 0.9, "ding": 0.9, "success": 1.5,
               "shutter": 0.6, "whoosh": 1.5, "swoosh": 1.2, "page": 1.0}


def expand_cues(cues):
    """"every"+"count" 展开成多条（如 card[i].popAt = 55 + 6*i → {"frame":55,"every":6,"count":5}）；
    "sfx" 是列表时轮流用。展开出来的同组音效算一组（检查密度时只算一次）。"""
    out = []
    for g, c in enumerate(cues):
        n = int(c.get("count", 1))
        for i in range(n):
            d = dict(c)
            if "frame" in c:
                d["frame"] = c["frame"] + i * c.get("every", 0)
            else:
                d["at"] = float(c["at"]) + i * c.get("every", 0)
            if isinstance(c["sfx"], list):
                d["sfx"] = c["sfx"][i % len(c["sfx"])]
            d["_group"], d["_idx"], d["_n"] = g, i, n
            out.append(d)
    return out


def segment(f, start, length, base):
    """从长录音里截一段（"from"/"len"），存在原文件旁的 片段\\ 里，方便 Remotion 直接引用。"""
    out = base / "片段" / f"{f.stem}-{start:g}s-{length:g}s.wav"      # 存进项目（cues.json 旁），不往本机库里写
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", str(start), "-t", str(length), "-i", str(f),
                        "-af", f"afade=t=in:d=0.003,afade=t=out:st={max(0, length - 0.03):.3f}:d=0.03",
                        "-ar", "48000", "-c:a", "pcm_s16le", str(out)], check=True)
    return out


def place(a):
    """cues.json：每条 {"frame": 帧 或 "at": 秒, "sfx": "文件" 或 ["变体1", "变体2"], "kind": "click|pop|whoosh|...",
    "align": "onset|peak", "peak": 目标峰值dBFS 或 "db": 相对加减, "from"/"len": 截取原文件某段, "every"/"count": 重复}
    算出每个音效该从哪一帧开始放，让它的起音点（或最响点）落在动作那一帧：宁早不晚，最多早 1 帧。"""
    import random
    cues_p = Path(a.cues)
    cues = expand_cues(load_json(cues_p, None))
    base = cues_p.parent
    plan, cache, warns = [], {}, []
    prev_file = None
    for k, c in enumerate(cues):
        f = Path(c["sfx"]) if Path(c["sfx"]).is_absolute() else base / c["sfx"]
        if "from" in c or "len" in c:
            f = segment(f, float(c.get("from", 0)), float(c.get("len", 10)), base)
        if f not in cache:
            cache[f] = analyze_file(f)
        i = cache[f]
        kind = c.get("kind", "other")
        hit = c["frame"] / a.fps if "frame" in c else float(c["at"])
        align = c.get("align", "onset")
        off = i["peak_t"] if align == "peak" else i["onset"]
        start = hit - off
        # 同一个文件接连出现（或同组重复）就加一点变化：音量 ±1.5dB、音高 ±0.5 个半音，免得像机关枪
        rng = random.Random(k * 7919 + 17)
        vary = c.get("vary", c["_n"] > 1 or f == prev_file)
        jitter_db = rng.uniform(-1.5, 1.5) if vary else 0.0
        rate = 2 ** (rng.uniform(-0.5, 0.5) / 12) if vary else 1.0
        prev_file = f
        if "peak" in c:
            gain = float(c["peak"]) - i["peak_db"]
        elif "db" in c:
            gain = float(c["db"])
        else:
            gain = KIND_PEAK.get(kind, KIND_PEAK["other"]) - i["peak_db"]
        gain = round(gain + jitter_db, 2)
        frame = math.floor(start * a.fps + 1e-6)        # 向下取整：声音只会早（≤1 帧），不会晚
        lead = start - frame / a.fps
        from_frame = max(0, frame)
        trim = max(0.0, -frame / a.fps)
        plan.append({"sfx": str(f), "kind": kind, "hit": round(hit, 3), "start": round(max(0.0, frame / a.fps), 4),
                     "trim": round(trim, 4), "from_frame": from_frame, "trim_frames": round(trim * a.fps),
                     "lead_ms": round(lead * 1000), "gain_db": gain, "volume": round(10 ** (gain / 20), 4),
                     "rate": round(rate, 4), "align": align, "offset": off, "note": c.get("note", ""),
                     "group": c["_group"], "end": round(hit - off + i["tail_end"], 3), "len": i["tail_end"] - i["onset"]})
        lim = KIND_MAXLEN.get(kind)
        if lim and c["_idx"] == 0 and i["tail_end"] - i["onset"] > lim:
            warns.append(f"{f.name}：{kind} 声有 {i['tail_end'] - i['onset']:.2f}s，偏长（建议 ≤{lim}s），可 prep --max 截短或加 from/len")
    # 检查：同一时刻太密（按组算，2 秒内超过 4 组）、尾音压到下一个动作、同一个声音反复用
    hits = sorted((p["hit"], p["group"]) for p in plan)
    for t0, _ in hits:
        groups = {g for t, g in hits if t0 <= t < t0 + 2}
        if len(groups) > 4:
            warns.append(f"{t0:.2f}s 起 2 秒内有 {len(groups)} 组音效，偏密（专业片子一般每秒 1～2 个重点）。不是每个动作都要出声")
            break
    from collections import Counter
    size = Counter(p["group"] for p in plan)
    single = [p for p in plan if size[p["group"]] == 1]          # 重复组（打字、一串卡片）本来就密，不查重叠
    for p, q in zip(single, single[1:]):
        if p["end"] > q["hit"] + 0.05 and p["kind"] == q["kind"]:
            warns.append(f"{Path(p['sfx']).name} 的尾音拖到 {p['end']}s，压到了 {q['hit']}s 的下一个 {q['kind']}")
    for f, n in Counter(p["sfx"] for p in single).items():
        if n >= 3:
            warns.append(f"{Path(f).name} 单独用了 {n} 次，听着会单调：换成变体列表 \"sfx\": [...]，或减少次数")
    print("动作时刻\t音效从(帧)\t早\t对齐\t增益\t音效")
    for p in plan:
        print(f"{p['hit']}s\t{p['start']}s({p['from_frame']})\t{p['lead_ms']}ms\t{p['align']}(+{p['offset']}s)\t"
              f"{p['gain_db']:+.1f}dB{' 变调' + format((p['rate'] - 1) * 100, '+.1f') + '%' if p['rate'] != 1 else ''}\t"
              f"{Path(p['sfx']).name} {p['note']}")
    for w in dict.fromkeys(warns):
        print(f"提醒：{w}")
    out_json = cues_p.with_name(cues_p.stem + "-排好.json")
    save_json(out_json, {"fps": a.fps, "cues": plan, "warnings": list(dict.fromkeys(warns))})
    print(f"\n排好的表：{out_json}\nRemotion 里：<Sequence from={{from_frame}}><Audio src={{staticFile(..)}} startFrom={{trim_frames}} volume={{volume}}/></Sequence>"
          "（Remotion 不变调，只用音量变化；要音高变化用 --mix 出的音效轨）")
    if a.mix:
        length = a.length or max(p["start"] + cache[Path(p["sfx"])]["duration"] for p in plan) + 0.5
        # 12-05 改：amix 后接 apad 在 FFmpeg 9 上会卡死（全部输入结束后不再出数据），
        # 改成先放一路定长静音当第 1 路，amix 按第 1 路定时长（duration=longest+atrim 实测会短 4 秒，不用）
        args, fl = [FFMPEG, "-v", "error", "-y"], [f"anullsrc=r=48000:cl=stereo:d={length:.3f}[z]"]
        for k, p in enumerate(plan):
            args += ["-i", p["sfx"]]
            pitch = f"asetrate={48000 * p['rate']:.1f},aresample=48000," if p["rate"] != 1 else ""
            fl.append(f"[{k}:a]aresample=48000,{pitch}aformat=channel_layouts=stereo,atrim=start={p['trim']},asetpts=PTS-STARTPTS,"
                      f"volume={p['gain_db']}dB,adelay={int(round(p['start'] * 1000))}:all=1[s{k}]")
        fl.append("[z]" + "".join(f"[s{k}]" for k in range(len(plan))) + f"amix=inputs={len(plan) + 1}:normalize=0:"
                  f"dropout_transition=0:duration=first,alimiter=limit=0.95:level=disabled[out]")
        args += ["-filter_complex", ";".join(fl), "-map", "[out]", "-c:a", "pcm_s16le", a.mix]
        subprocess.run(args, check=True, timeout=600)
        print(f"音效轨：{a.mix}（{length:.2f}s，可再用 mix_music.py 和配音配乐混）")


# ---------------------------------------------------------------- 试听页

def audition(a):
    last = load_json(LAST, {})
    if not last:
        sys.exit("还没有搜索记录")
    qs = a.query or list(last)[-a.recent:]
    cards = []
    for q in qs:
        rows = last.get(q, {}).get("rows", [])
        items = []
        for r in rows:
            src = r.get("preview") or ""
            if r["key"].startswith("lo:"):
                src = (LIB / r["path"]).as_uri()
            pop = f"↓{r['downloads']} ★{r.get('rating') or '-'}（{r.get('votes', 0)} 人）" if r.get("downloads") is not None else ""
            items.append(f"<div class=it><b>{html.escape(r['key'])}</b> <span>{r['dur']}s · {html.escape(r['license'])} · {pop}</span>"
                         f"<div class=t>{html.escape(r.get('title', ''))}</div><div class=d>{html.escape(r.get('desc') or r.get('tags') or '')}</div>"
                         f"<audio controls preload=none src=\"{html.escape(src)}\"></audio></div>")
        cards.append(f"<h2>{html.escape(q)}</h2><div class=g>{''.join(items) or '没有结果'}</div>")
    doc = f"""<!doctype html><meta charset=utf-8><title>音效试听</title><style>
body{{font:15px/1.5 "Microsoft YaHei",sans-serif;background:#0f1a2e;color:#e6edf7;margin:24px}}h2{{color:#7cc4ff;margin-top:28px}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}}.it{{background:#18263f;border-radius:10px;padding:12px}}
.it span{{color:#9fb3cc;font-size:13px}}.t{{margin:4px 0}}.d{{color:#9fb3cc;font-size:12px;min-height:18px}}audio{{width:100%;margin-top:6px}}
</style><h1>音效试听（{now()}）</h1><p>听完把想要的编号（比如 fs:12345）告诉 Claude。</p>{''.join(cards)}"""
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    print(out)


# ---------------------------------------------------------------- 本机库索引

def probe_dur(f):
    p = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True)
    try:
        return round(float(p.stdout.strip()), 2)
    except ValueError:
        return 0.0


def cmd_index(a):
    build_index()
    if Path(CLAP_PY).exists():                      # 顺便给新文件算 CLAP 向量（只算新增/改过的）
        p = subprocess.run([CLAP_PY, str(Path(__file__).with_name("clap_search.py")), "index"],
                           capture_output=True, text=True, encoding="utf-8")
        print((p.stdout.strip().splitlines() or ["CLAP 向量：失败 " + p.stderr[-200:]])[-1])


def build_index(quiet=False):
    lib = {x["lib_file"].replace("\\", "/"): x for x in load_json(LIB_MANIFEST, {"assets": []})["assets"]}
    old = {r["path"]: r for r in (load_json(INDEX, {}) or {}).get("files", []) if "stamp" in r}
    files = []
    for d, lic in LOCAL_DIRS.items():
        root = LIB / d
        if not root.exists():
            continue
        # 文件夹里的 来源和许可.md 表格（| 文件 | 原名 | 点赞 |）：第二列当英文标签（用英文搜得到中文文件名），第三列是数字就当点赞数
        names, likes = {}, {}
        for md in root.rglob("来源和许可.md"):
            for m in re.finditer(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|(?:\s*(\d+)\s*\|)?", md.read_text(encoding="utf-8"), re.M):
                names[m[1]] = m[2]
                if m[3]:
                    likes[m[1]] = int(m[3])
        for f in sorted(root.rglob("*")):
            if f.suffix.lower() not in AUDIO_EXT or f.name.endswith(".part"):
                continue
            rel = f.relative_to(LIB).as_posix()
            m = lib.get(rel)
            st = f.stat()
            stamp = f"{st.st_size}-{int(st.st_mtime)}"
            prev = old.get(rel)
            dur = m["dur"] if m else (prev["dur"] if prev and prev["stamp"] == stamp else probe_dur(f))   # 文件没变就不重测
            files.append({"key": "lo:" + hashlib.md5(rel.encode()).hexdigest()[:8], "source": "本机", "stamp": stamp,
                          "path": rel, "title": m["title"] if m else (f"{f.stem}（{names[f.name]}）" if f.name in names else f.stem), "dur": dur,
                          "license": m["license"] if m else (lic or "?"), "likes": likes.get(f.name),
                          "tags": (m.get("tags", "") if m else "") + " " + names.get(f.name, "") + " " + rel.split("/")[1],
                          "desc": (m.get("desc") or "") if m else "", "author": m.get("author", "") if m else ""})
    idx = {"built": now(), "files": files}
    save_json(INDEX, idx)
    if not quiet:
        from collections import Counter
        print(f"{INDEX}：{len(files)} 个音效", dict(Counter(x["license"] for x in files)))
    return idx


# ---------------------------------------------------------------- 杂项

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_json(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(p, data):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("search")
    s.add_argument("query")
    s.add_argument("--src", default="local,mixkit,freesound", help="local,mixkit,freesound,openverse 任选")
    s.add_argument("--license", choices=("safe", "by"), default="safe", help="safe=CC0+Mixkit（不用署名）；by=再加 CC BY")
    s.add_argument("--max", type=float, help="最长秒数")
    s.add_argument("--min", type=float, default=0)
    s.add_argument("-n", type=int, default=6, help="每个来源显示几条")
    s.add_argument("--pages", type=int, default=2, help="Freesound 按相关度抓几页（每页 15 条）再排序")
    s.add_argument("--sort", choices=("downloads", "rating", "short", "relevance"), default="downloads",
                   help="Freesound 排序：下载量（默认）/ 评分（评分人数不到 10 的靠后）/ 最短 / 网站相关度")
    s.add_argument("--urls", action="store_true", help="显示试听地址")
    s.add_argument("--describe", help='用 CLAP 按这句英文描述给候选打"像不像"分并重排，如 "soft paper sliding on a table"（慢 20 秒左右）')
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=search)
    g = sp.add_parser("get")
    g.add_argument("keys", nargs="+")
    g.add_argument("--to", required=True, help="项目里放音效的文件夹，例如 public/sfx")
    g.add_argument("--license", choices=("safe", "by"), default="safe")
    g.set_defaults(fn=get)
    z = sp.add_parser("analyze")
    z.add_argument("files", nargs="+")
    z.set_defaults(fn=analyze)
    p = sp.add_parser("prep")
    p.add_argument("src")
    p.add_argument("dst")
    p.add_argument("--max", type=float, help="最长保留几秒")
    p.add_argument("--fade", type=float, default=0.08, help="尾部淡出秒数")
    p.add_argument("--peak", type=float, default=-3, help="峰值调到多少 dB")
    p.add_argument("--keep-head", action="store_true", help="不剪开头空白")
    p.set_defaults(fn=prep)
    c = sp.add_parser("place")
    c.add_argument("cues")
    c.add_argument("--fps", type=float, default=30)
    c.add_argument("--mix", help="顺便混成一条音效轨 WAV")
    c.add_argument("--length", type=float, help="音效轨总长（秒），一般填视频长度")
    c.set_defaults(fn=place)
    u = sp.add_parser("audition")
    u.add_argument("--query", nargs="*", help="只放这几次搜索（默认最近几次）")
    u.add_argument("--recent", type=int, default=6)
    u.add_argument("--out", default=str(DL / "试听.html"))
    u.set_defaults(fn=audition)
    l = sp.add_parser("listen")
    l.add_argument("files", nargs="+")
    l.add_argument("--out", required=True, help="输出 mp3")
    l.add_argument("--gap", type=float, default=0.6, help="每个候选后留几秒空白")
    l.add_argument("--db", type=float, default=0, help="在峰值统一到 -3dB 之后再整体加减")
    l.add_argument("--blind", action="store_true", help="盲听：打乱顺序，答案写进 <输出名>-答案.txt")
    l.set_defaults(fn=listen)
    i = sp.add_parser("index")
    i.set_defaults(fn=cmd_index)
    a = ap.parse_args()
    try:
        sys.exit(a.fn(a) or 0)
    except urllib.error.URLError as e:
        sys.exit(f"网络错误：{getattr(e, 'reason', e)}（检查代理软件是否开着）")


if __name__ == "__main__":
    main()
