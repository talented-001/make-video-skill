"""一键检查安装：看看做视频总导演要用的东西装齐没有，缺了哪样、去哪装。只检查，不改你电脑上的任何东西。

用法：python 检查安装.py
  ✔ 装好了   ✘ 必需的还缺   △ 可选的没装（用到那一步才需要）
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SKILL = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("MAKE_VIDEO_HOME") or Path.cwd())
MODELS = Path(os.environ.get("MV_MODELS") or SKILL / "models")
miss = []


def show(ok, name, detail="", fix="", need=True):
    mark = "✔" if ok else ("✘" if need else "△")
    print(f" {mark} {name}" + (f"：{detail}" if detail else ""))
    if not ok and fix:
        print(f"     → {fix}")
    if not ok and need:
        miss.append(name)


def tool(env, name):
    p = os.environ.get(env) if env else None
    return p if p and Path(p).exists() else shutil.which(name)


def version(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except Exception:
        return ""


def find_skill(name):
    """在常见的 skill 目录里找名字以 name 开头的 skill 文件夹。"""
    roots = [SKILL.parent, Path.home() / ".claude" / "skills", HOME / ".claude" / "skills"]
    for r in roots:
        if not r.exists():
            continue
        for p in r.rglob("SKILL.md"):
            if p.parent.name.startswith(name) and len(p.relative_to(r).parts) <= 5:
                return p.parent
    return None


print(f"skill 文件夹：{SKILL}")
print(f"工作区（MAKE_VIDEO_HOME）：{HOME}" + ("" if os.environ.get("MAKE_VIDEO_HOME") else "  （没设，先用当前文件夹）"))

print("\n【基础工具】")
show(sys.version_info >= (3, 10), "Python 3.10 以上", sys.version.split()[0], "到 python.org 装新版")
node = tool(None, "node")
show(bool(node), "Node.js", version([node, "--version"]) if node else "没找到", "到 nodejs.org 装长期支持版（LTS），装完新开窗口")
for env, name in (("FFMPEG", "ffmpeg"), ("FFPROBE", "ffprobe")):
    p = tool(env, name)
    show(bool(p), name, version([p, "-version"])[:40] if p else "没找到",
         f"到 ffmpeg.org 下载 Windows 版，把 bin 文件夹加进 PATH，或设环境变量 {env}")
uv = tool("UV", "uv")
show(bool(uv), "uv", version([uv, "--version"]) if uv else "没找到", "到 github.com/astral-sh/uv 装（配音后期压音调要用）")

print("\n【Python 库】（缺的用 pip install 名字 装）")
for mod, pkg in (("numpy", "numpy"), ("PIL", "pillow"), ("sherpa_onnx", "sherpa-onnx"),
                 ("rapidocr_onnxruntime", "rapidocr_onnxruntime"), ("torch", "torch"), ("speechbrain", "speechbrain")):
    show(importlib.util.find_spec(mod) is not None, pkg, "", f"pip install {pkg}")

print(f"\n【模型】（放在 {MODELS}，或设 MV_MODELS 指到别处）")
for name, src in (("sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17", "github.com/k2-fsa/sherpa-onnx 的 asr-models 发布页"),
                  ("silero_vad.onnx", "github.com/snakers4/silero-vad"),
                  ("spkrec-ecapa-voxceleb", "huggingface.co/speechbrain/spkrec-ecapa-voxceleb")):
    show((MODELS / name).exists(), name, "", f"从 {src} 下载")

print("\n【配音】")
voice = SKILL / "assets" / "voice"
show((voice / "参考录音.wav").exists() and (voice / "参考录音文字.txt").exists(), "你的参考录音",
     str(voice), "录一段 10～30 秒自己的声音，放 参考录音.wav 和 参考录音文字.txt（见那里的 README）")
api = os.environ.get("VOICESTUDIO_API", "http://127.0.0.1:3900")
try:
    up = urllib.request.urlopen(api + "/health", timeout=3).status == 200
except Exception:
    up = False
exe = os.environ.get("VOICESTUDIO_EXE")
show(up or bool(exe and Path(exe).exists()), "VoiceStudio",
     "正在运行" if up else ("没运行，但设了 VOICESTUDIO_EXE，配音时会自动打开" if exe and Path(exe).exists() else "没运行"),
     "到 github.com/debpalash/VoiceStudio 装，在里面下载 VoxCPM2 模型；打开它，或设 VOICESTUDIO_EXE 让脚本自动打开")

print("\n【素材】")
music = HOME / "素材库" / "配乐"
n = len(list(music.rglob("*.mp3"))) if music.exists() else 0
show(n > 0, "配乐库", f"{music}（{n} 首）", "python scripts\\下载配乐.py   （照清单从 incompetech 官网下 22 首，CC BY 要署名）", need=False)
sfx = find_skill("sfx-pick")
lib = Path(os.environ.get("SFX_LIB") or (sfx / "素材库" if sfx else ""))
k = len(list((lib / "音效-CC0").rglob("*.ogg"))) if sfx and (lib / "音效-CC0").exists() else 0
show(bool(sfx) and k > 0, "找音效 skill（sfx-pick）和自带音效", f"{sfx}（Kenney 音效 {k} 个）" if sfx else "没找到",
     "把仓库里 extras\\sfx-pick 整个文件夹放进 .claude\\skills\\", need=False)

print("\n【Remotion 项目】")
vs = HOME / "video-samples"
show((vs / "node_modules" / "remotion").exists(), "video-samples", str(vs),
     "在工作区里运行 npx create-video@latest，项目名起 video-samples，再把 extras\\remotion\\src 里的文件复制进它的 src\\", need=False)

print("\n【其他 skill】（按需）")
for name, src in (("remotion-best-practices", "Remotion 官方 skills"),
                  ("huashu-video-outline", "github.com/alchaincyf/huashu-skills"),
                  ("huashu-script-polish", "github.com/alchaincyf/huashu-skills"),
                  ("motion-prompt", "github.com/showheyohtaki/motion-prompt")):
    show(bool(find_skill(name)), name, "", f"从 {src} 装", need=False)
mp = os.environ.get("MOTION_PROMPT_BASE")
show(bool(mp and Path(mp).exists()), "MOTION_PROMPT_BASE", mp or "没设", "设成 motion-prompt skill 里的 data\\v1 文件夹（取效果代码.py 用）", need=False)
cp = os.environ.get("CHROME_PATH")
show(bool(cp and Path(cp).exists()), "CHROME_PATH", cp or "没设", "设成一个无界面浏览器的路径（网页截图.mjs 用；Remotion 项目里自带一个）", need=False)

print()
if miss:
    print(f"还缺 {len(miss)} 样必需的：{'、'.join(miss)}。装好后再跑一次这个检查。")
    sys.exit(1)
print("必需的都齐了。新开一个 Claude Code 对话，说“做个讲 XX 的视频”试试。")
