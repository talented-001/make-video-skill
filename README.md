# 做视频总导演（make-video）

一个给 [Claude Code](https://claude.com/claude-code) 用的 skill：**你用大白话说想做什么视频，它当“导演”，按固定流程调用别的 skill 和脚本，一步步做出成片和发布材料。**

作者是零基础、用 AI 做抖音知识/工具介绍视频的普通人，这个 skill 是做视频时一条条审片意见攒出来的。

> ⚠️ 这是作者自己日常用的工作流，**只在 Windows 上测过**，依赖很多要另外安装的工具（配音软件、模型、Python 库等），**下载下来不能直接出片**。仓库带了一个“检查安装”脚本告诉你缺什么、去哪装，还带了 Kenney 的 CC0 音效和“一键下配乐”脚本，但配音软件和模型还是要你自己装。适合有点动手能力、愿意照着改的人。

## 它能干什么

说一句话，它先认出是哪一类活，再走对应流程：

| 你说的 | 它做的 |
|---|---|
| “做个讲 XX 的视频” | 科普/讲解视频：定方向 → 查事实 → 写稿 → 画面样片 → 配音 → 音效配乐 → 检查 → 发布材料 |
| “实测一下 X”“介绍一下 X 这个工具” | 先真装、真做一个成品、记实测记录，再按上面的流程做 |
| “比一比这几个工具” | 同等条件对比测评 |
| “把这段剪一下 / 去掉废话 / 加字幕” | 剪辑现成素材：列剪辑点 → 粗剪 → 字幕 → 配乐 |
| “写一段介绍 X 的文案” | 只写口播稿，不做视频 |
| “只配音 / 只加配乐 / 只烧字幕” | 直接跑对应脚本 |

全程会在 **4 个地方停下来让你挑**：方向、稿子、画面样片、配音。默认先做画面样片、你点头了再配音。

它自己不写稿、不画画面，而是叫“工人”：写稿交给花叔的文案 skill，画面用 Remotion 写代码做，配音用本地的 VoxCPM2，音效、配乐、检查各有脚本。

## 文件夹里有什么

```
SKILL.md              总流程：认活、每一站叫谁、在哪停下来问
references/
  规矩.md             作者审片时定下的全部要求（稿子、配音、画面、声音、发布），是这个 skill 的核心
  画面动效.md         攒下来的动效手法（代码在作者自己的 Remotion 项目里，仓库没带）
  样片检查员.md       交片前起一个“只看成品”的独立检查子代理的提示词
  脚本用法.md         每个脚本做什么、用什么跑
  工具实测.md / 剪辑流程.md / 日更快模板.md / 工具箱系列.md   各类活的细则
  选择记录.md / 发布记录.md   空表，给你自己记
scripts/              配音、字幕、配乐、画面检查、文字检查、计时等脚本（Python / Node）
  检查安装.py         一键检查：要用的东西装齐没有，缺了哪样、去哪装（只看不改）
  下载配乐.py         一键下配乐：照清单从 incompetech 官网下 22 首（CC BY，要署名）
assets/voice/         放你自己的参考录音（仓库里是空的，见里面的 README）
assets/配乐清单.json  作者用的 22 首配乐：分类、时长、速度、情绪、下载网址、署名
extras/               配套：sfx-pick（找音效，自带 Kenney 10 个 CC0 音效包）、handoff（交接本）两个 skill，和 Remotion 通用代码
```

## 快速开始

1. 下载仓库，整个文件夹放进 `.claude\skills\make-video\`（细节见下面“怎么装进 Claude Code”）；`extras\sfx-pick` 和 `extras\handoff` 也各自放进 `.claude\skills\`。
2. 在 skill 文件夹里跑检查，照提示把缺的装上，直到没有 ✘：
   ```
   python scripts\检查安装.py
   ```
3. 下配乐（约 135MB，已下好的会跳过）：
   ```
   python scripts\下载配乐.py
   ```
4. 给找音效建索引（自带的 753 个 Kenney 音效马上就能搜）：
   ```
   python <sfx-pick 文件夹>\scripts\sfx.py index
   ```
5. 新开一个 Claude Code 对话，说“做个讲 XX 的视频”。

## 要先装什么

**都不在这个仓库里**，请到原作者那里装，许可以原作者为准。

### 必装

| 东西 | 干什么用 | 去哪装 | 许可 |
|---|---|---|---|
| Claude Code | 跑这个 skill | claude.com/claude-code | — |
| Node.js | Remotion 要用 | nodejs.org | MIT |
| Remotion | 用代码做视频画面 | github.com/remotion-dev/remotion | Remotion 许可：个人和 3 人以下公司免费，更大的公司要买（见 remotion.dev/license） |
| Remotion 的 Claude Code skill（`remotion-best-practices` 等） | 教 Claude 写 Remotion | Remotion 官方 skills | 见原仓库 |
| FFmpeg | 剪辑、混音、抽帧 | ffmpeg.org | LGPL / GPL |
| Python 3 | 跑脚本 | python.org | PSF |

### 配音（用自己的声音）

| 东西 | 干什么用 | 去哪装 | 许可 |
|---|---|---|---|
| VoiceStudio | 本地配音软件，脚本通过它的接口配音 | github.com/debpalash/VoiceStudio | AGPL-3.0 |
| VoxCPM2 模型（在 VoiceStudio 里下载） | 照你的参考录音生成配音 | github.com/OpenBMB/VoxCPM | Apache-2.0（可商用） |
| uv | `voice_post.py` 临时装 praat-parselmouth 用 | github.com/astral-sh/uv | MIT / Apache-2.0 |
| praat-parselmouth（uv 自动装） | 压音调起伏 | PyPI | GPL-3.0 |

### 检查、字幕、挑配音用的 Python 库和模型

```
pip install numpy pillow sherpa-onnx rapidocr_onnxruntime torch speechbrain
```

模型放到 `models/` 文件夹（或者用环境变量 `MV_MODELS` 指到别处）：

| 模型文件夹 / 文件 | 用在 | 来源 |
|---|---|---|
| `sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17` | 语音转文字（字幕、检查配音读没读对） | sherpa-onnx 的预训练模型发布页（k2-fsa/sherpa-onnx），许可见模型页 |
| `silero_vad.onnx` | 找停顿 | snakers4/silero-vad（MIT） |
| `spkrec-ecapa-voxceleb` | 比较配音像不像本人 | Hugging Face 上的 speechbrain/spkrec-ecapa-voxceleb（Apache-2.0） |

### 写稿、画面用到的其他 skill（按需）

| skill | 用在 | 作者 / 来源 | 许可 |
|---|---|---|---|
| huashu-video-outline、huashu-script-polish、huashu-video-check、huashu-proofreading | 定方向、写稿、审稿 | 花叔 github.com/alchaincyf/huashu-skills | MIT |
| motion-prompt | 查动效名称和参考代码 | github.com/showheyohtaki/motion-prompt | MIT |
| video-shotcraft | 宣传片式镜头卡 | Vincentwei1021 | Apache-2.0 |
| openfilm | 换工具：最快出片 | github.com/openfilm/openfilm | MIT |
| huashu-art-motion | 换工具：艺术风格动画 | 花叔 alchaincyf | MIT |
| hyperframes | 换工具：现成转场组件 | github.com/heygen-com/hyperframes | Apache-2.0 |
| video-talkcraft | 换工具（只在你同意时） | Vincentwei1021 | **PolyForm 非商业**，商用要找作者授权 |
| marketing-skills 的 social | 写稿参考 | marketingskills 合集 | 见原仓库 |

### 配套：作者自己做的，放在 `extras/` 里

| 文件夹 | 是什么 | 怎么用 |
|---|---|---|
| `extras/sfx-pick/` | 找音效 skill：搜本机库 / Mixkit / Freesound，按许可过滤，量起音点，按动画帧号自动卡点 | 跟本 skill 一样整个文件夹放进 `.claude\skills\`；说明见里面的 README |
| `extras/handoff/` | 交接本 skill：一个对话做不完时把计划和进度写进文件，新对话接着干 | 放进 `.claude\skills\` |
| `extras/remotion/src/` | 作者 Remotion 项目里的通用代码：`brand/`（品牌壳：角标、字幕、片尾卡、封面模板）、`daily/`（日更快模板）、`lib/`（`timing.ts` 估时间、`words.ts` 逐字时间） | 复制进你自己 Remotion 项目的 `src\`，在 `Root.tsx` 登记；`brand.tsx` 里的 `NAME` 换成你的账号名 |

`douyin-summary` 不用装：作者只是借它的 Python 环境，照上面的 `pip install` 装好就行。

`extras/remotion` 里用到的截图、配音、音效文件（`staticFile(...)` 指的那些）不在仓库里，换成你自己的；`daily/episodes/openmotion.ts` 是作者一条日更的示例。各条片子的画面代码（`画面动效.md` 里提到的 `director04` 等）没放进来。

### 素材

- **配乐**（仓库不带音频，带清单和下载脚本）：作者用的是 Kevin MacLeod 在 incompetech.com 发布的 22 首曲子（CC BY 4.0，**用了哪首，简介里必须写那首的署名**）。跑 `python scripts\下载配乐.py` 会照 `assets\配乐清单.json` 从官网下到 `<工作区>\素材库\配乐\`（按情绪分 6 个文件夹），同时写一份 `来源和许可.md`，署名照抄里面的就行。想加别的曲子，照清单格式加一条再跑一次：
  ```json
  {"分类": "轻快科普", "文件": "轻快科普/曲名.mp3", "曲名": "...", "时长": "03:25",
   "速度BPM": "96", "情绪": "...", "来源": "mp3 下载网址", "署名": "简介里要写的署名那一行"}
  ```
- **音效**：`extras\sfx-pick\素材库\音效-CC0\` 自带 Kenney 的 10 个音效包（753 个，CC0，可商用不用署名）。作者另外还用 Mixkit、Freesound（只挑 CC0）、Pixabay 的音效，这几家的许可不允许再分发，所以不带：sfx-pick 会现搜现下 Mixkit 和 Freesound，Pixabay 要你自己下载。
- **品牌壳**（角标、字幕样式、片尾卡、封面模板）：`规矩.md` 里写的是作者自己账号的样式，组件代码在 `extras/remotion/src/brand/`，换成你自己的账号名和样式。

## 怎么装进 Claude Code

1. 把这个仓库下载下来（绿色 Code 按钮 → Download ZIP，或 `git clone`）。
2. 把整个文件夹放进 Claude Code 的 skill 目录，二选一：
   - 只在某个项目里用：`<你的项目>\.claude\skills\make-video\`
   - 所有项目都能用：`C:\Users\<你的用户名>\.claude\skills\make-video\`
   放好后文件夹里要直接能看到 `SKILL.md`。
3. 把你的参考录音放进 `assets\voice\`（见那里的 README）。
4. 设环境变量（PowerShell 里用 `setx 名字 值`，新开窗口生效；工具已在 PATH 里的可以不设）：

   | 环境变量 | 是什么 | 不设时 |
   |---|---|---|
   | `MAKE_VIDEO_HOME` | 你的工作区：放作品、Remotion 项目、素材库的文件夹 | 当前文件夹 |
   | `FFMPEG` / `FFPROBE` | ffmpeg、ffprobe 的完整路径 | 用 PATH 里的 |
   | `UV` | uv 的完整路径 | 用 PATH 里的 |
   | `MV_MODELS` | 上面三个模型所在的文件夹 | 本 skill 下的 `models\` |
   | `VOICESTUDIO_API` | VoiceStudio 接口地址 | `http://127.0.0.1:3900` |
   | `VOICESTUDIO_EXE` | VoiceStudio.exe 路径（设了才会自动启动） | 要你手动打开 |
   | `VOICESTUDIO_PROXY` | VoiceStudio 下载模型要走的代理（可选） | 不用代理 |
   | `MOTION_PROMPT_BASE` | motion-prompt skill 里 `data\v1` 文件夹（`取效果代码.py` 用） | 必须设才能用这个脚本 |
   | `CHROME_PATH` | 无界面浏览器路径（`网页截图.mjs` 用） | 必须设才能用这个脚本 |
   | `MV_SIGNATURE` | 你的账号名（`文字检查.py` 不把片尾落款当字幕） | 不排除 |
   | `MV_FONT` | 联系表上写字用的字体 | 微软雅黑粗体 |

5. 跑 `python scripts\检查安装.py`，没有 ✘ 了再新开一个 Claude Code 对话，说“做个讲 XX 的视频”试试。

## 已知限制

- **只在 Windows 11 上测过**。脚本大多是 Python，理论上能跨平台，但没试过。
- 说明文档里大量写着 `<工作区>\video-samples\src\...`、`<工作区>\作品\...` 这样的路径，那是作者本机的布局，要按你自己的改。通用的 Remotion 代码在 `extras/remotion/`，但各条片子的画面代码没放进来，用到时让 Claude 照说明重写。
- `规矩.md` 是作者按自己账号的口味定的（横屏、暗色金线、宋体、固定配乐音量等），可以当参考，按你的喜好改。
- 配音只接了 VoiceStudio + VoxCPM2；换别的配音工具要改 `dub.py`。
- 做一条精品视频要跑很多轮，**很费 Claude 的用量**。

## 许可

本仓库里作者自己写的部分（SKILL.md、references、scripts）按 [Apache-2.0 许可](LICENSE) 发布。里面提到的其他工具、skill、模型、素材都归各自的作者，按各自的许可使用；本仓库不包含它们的程序或模型文件。

唯一带进来的别人的素材是 `extras/sfx-pick/素材库/音效-CC0/` 里 Kenney（kenney.nl）的 10 个音效包，许可 CC0 1.0（公共领域，可以自由分发、商用），每个包里保留了原来的 `License.txt`。`assets/配乐清单.json` 只是曲目信息和官网网址，音频要用 `下载配乐.py` 从官网下载。
