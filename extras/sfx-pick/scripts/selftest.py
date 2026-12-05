#!/usr/bin/env python3
"""sfx-pick 自检：改过脚本、升级 ffmpeg、网站改版后跑一遍。

  python selftest.py            只测本机（不联网，约 10 秒）
  python selftest.py --online   再测 Mixkit / Freesound / Openverse 能不能搜、许可能不能核对
"""
import argparse, json, sys, tempfile, types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sfx  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
        print(f"  通过  {name}")
    else:
        fail += 1
        print(f"  失败  {name}  {detail}")


def ns(**kw):
    base = dict(license="safe", max=None, min=0, n=8, pages=1, sort="downloads", urls=False, json=False)
    base.update(kw)
    return types.SimpleNamespace(**base)


def offline(tmp):
    print("== 许可规则")
    check("CC0 / Mixkit / Pixabay 默认放行", all(sfx.ok_license(x, "safe") for x in ("CC0", "Mixkit", "Pixabay")))
    check("CC BY 默认不放行、加 by 才放行", not sfx.ok_license("BY-4.0", "safe") and sfx.ok_license("BY-4.0", "by"))
    check("BY-NC / Sampling+ / 未知 永远不放行",
          not any(sfx.ok_license(x, "by") for x in ("BY-NC", "NC/其他:/licenses/by-nc/4.0", "Sampling+", "?")))

    print("== 本机库")
    idx = sfx.load_json(sfx.INDEX, None) or sfx.build_index(quiet=True)
    files = idx["files"]
    check("索引里有音效", len(files) > 100, f"只有 {len(files)} 个")
    bad = [f["path"] for f in files if f["license"] not in ("CC0", "Mixkit", "Pixabay") and not f["license"].startswith("BY-")]
    check("索引里没有许可不明的文件", not bad, str(bad[:3]))
    miss = [f["path"] for f in files if not (sfx.LIB / f["path"]).exists()]
    check("索引里的文件都还在", not miss, f"缺 {len(miss)} 个，跑 sfx.py index")
    rows = sfx.lo_search("click", ns())
    packs = {r["path"].split("/")[1] for r in rows[:6]}
    check("本机搜 click 有结果且来自多个包", len(rows) >= 3 and len(packs) >= 2, f"{len(rows)} 条，{packs}")

    print("== 测量")
    # 只用仓库自带的 Kenney 音效，别人下载后也能跑
    whoosh = sfx.LIB / "音效-CC0/kenney-sci-fi-sounds/Audio/laserLarge_001.ogg"
    i = sfx.analyze_file(whoosh)
    check("analyze 起音 ≤ 最响 ≤ 尾音 ≤ 时长", 0 <= i["onset"] <= i["peak_t"] <= i["tail_end"] <= i["duration"] + 0.01, str(i))
    check("analyze 有高频占比", isinstance(i.get("hf_db"), float))

    print("== 处理 / 卡点 / 连听")
    src = sfx.LIB / "音效-CC0/kenney-impact-sounds/Audio/impactBell_heavy_001.ogg"   # 1.7 秒，开头就最响
    out = tmp / "prep.wav"
    sfx.prep(ns(src=str(src), dst=str(out), max=0.5, fade=0.08, peak=-3, keep_head=False))
    j = sfx.analyze_file(out)
    check("prep 峰值 -3dB、开头没空白、不超过 0.5 秒",
          abs(j["peak_db"] + 3) < 0.3 and j["onset"] < 0.02 and j["duration"] <= 0.52, str(j))
    pk = sfx.analyze_file(src)["peak_t"]
    cues = tmp / "cues.json"
    cues.write_text(json.dumps([{"frame": 55, "sfx": str(src), "align": "peak"}]), encoding="utf-8")
    mix = tmp / "mix.wav"
    sfx.place(ns(cues=str(cues), fps=30, mix=str(mix), length=3))
    m = sfx.analyze_file(mix)
    target = 55 / 30
    check("place 最响点落在第 55 帧：不晚、最多早 1 帧", target - 1 / 30 - 0.012 <= m["peak_t"] <= target + 0.012,
          f"实际 {m['peak_t']}s，目标 {target:.3f}s（原文件最响在 {pk}s）")
    rep = tmp / "cues3.json"
    pop = sorted((sfx.LIB / "音效-CC0/kenney-ui-audio/Audio").glob("click*.ogg"))[:2]
    rep.write_text(json.dumps([{"frame": 55, "every": 6, "count": 5, "kind": "pop", "sfx": [str(x) for x in pop]},
                               {"at": 3, "kind": "click", "sfx": str(src), "from": 0, "len": 1.5}]), encoding="utf-8")
    sfx.place(ns(cues=str(rep), fps=30, mix=None, length=None))
    plan = json.loads((tmp / "cues3-排好.json").read_text(encoding="utf-8"))
    ps = plan["cues"]
    check("every/count 展开成 5 条、帧号 55+6i", [round(p["hit"] * 30) for p in ps[:5]] == [55, 61, 67, 73, 79])
    check("sfx 列表轮流用", ps[0]["sfx"] != ps[1]["sfx"] and ps[0]["sfx"] == ps[2]["sfx"])
    check("重复的有音量/音高变化", len({p["gain_db"] for p in ps[:5]}) > 2 and any(p["rate"] != 1 for p in ps[:5]))
    check("所有音效都不晚、最多早 1 帧", all(0 <= p["lead_ms"] <= 34 for p in ps if p["from_frame"] > 0), str([p["lead_ms"] for p in ps]))
    check("from/len 截的片段存在项目里", (tmp / "片段").exists() and "片段" in ps[5]["sfx"])
    check("太长的 click 会被提醒", any("偏长" in w for w in plan["warnings"]), str(plan["warnings"]))
    early = tmp / "cues2.json"
    early.write_text(json.dumps([{"at": 0.05, "sfx": str(src), "align": "peak"}]), encoding="utf-8")
    sfx.place(ns(cues=str(early), fps=30, mix=str(tmp / "mix2.wav"), length=2))
    m2 = sfx.analyze_file(tmp / "mix2.wav")
    check("place 提前到 0 秒前时自动剪掉前面", abs(m2["peak_t"] - 0.05) < 0.03, f"实际 {m2['peak_t']}s")
    lst = tmp / "连听.mp3"
    sfx.listen(ns(files=[str(src), str(whoosh)], out=str(lst), gap=0.3, db=0, blind=True))
    k = sfx.analyze_file(lst)
    check("listen 不爆音（峰值 ≤ -2.5dB）", k["peak_db"] <= -2.5, str(k["peak_db"]))
    check("listen --blind 写了答案文件", (tmp / "连听-答案.txt").exists())
    sfx.write_credits(tmp, [{"file": "a.mp3", "title": "T", "author": "A", "page": "p", "license": "BY-4.0", "changes": []}])
    check("署名文件列出要署名的条目", "需要署名" in (tmp / "音效署名.md").read_text(encoding="utf-8"))


def clap():
    print("== CLAP 语义搜索")
    if not (sfx.LIB / "音效向量.npz").exists():   # CLAP 是可选功能：没装专用环境、没建向量就跳过
        print("  跳过  没有 CLAP 向量库（可选功能，装好 CLAP 环境、设 SFX_CLAP_PYTHON 后跑 sfx.py index）")
        return
    if not Path(sfx.CLAP_PY).exists():
        check("CLAP 环境存在", False, sfx.CLAP_PY)
        return
    try:
        rows = sfx.clap_run("text", "shuffling playing cards", "-n", "3")
        check("按描述搜到扑克牌声（前 3 名里有 card）", any("card" in r["path"] for r in rows), str([r["path"] for r in rows]))
        ref = sfx.LIB / "音效-CC0/kenney-rpg-audio/Audio/bookFlip1.ogg"
        rows = sfx.clap_run("ref", str(ref), "-n", "3")
        check("参考声音找相似：第一名是它自己（像 ≈1）", rows and rows[0]["clap"] > 0.99 and "bookFlip1" in rows[0]["path"])
        check("参考声音找相似：第二名也很像", len(rows) > 1 and rows[1]["clap"] > 0.5, str(rows[1:2]))
    except Exception as e:
        check("CLAP 能运行", False, repr(e)[:200])


def online():
    print("== 联网")
    for name, fn, q in (("Mixkit", sfx.mk_search, "whoosh"), ("Freesound", sfx.fs_search, "whoosh"),
                        ("Openverse", sfx.ov_search, "whoosh")):
        try:
            rows = fn(q, ns())
            check(f"{name} 能搜到", len(rows) > 0)
            if name == "Freesound":
                check("Freesound 结果带下载量和评分", rows[0]["downloads"] > 0 and rows[0]["votes"] > 0)
        except Exception as e:
            check(f"{name} 能搜到", False, repr(e)[:150])
    try:
        d = sfx.fs_detail("9509")
        check("Freesound 详情页能核对许可（fs:9509 是 CC0）", d["license"] == "CC0", d["license"])
    except Exception as e:
        check("Freesound 详情页能核对许可", False, repr(e)[:150])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--no-clap", action="store_true", help="跳过 CLAP（要 20 秒左右）")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as t:
        offline(Path(t))
    if not a.no_clap:
        clap()
    if a.online:
        online()
    print(f"\n通过 {ok}，失败 {fail}")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
