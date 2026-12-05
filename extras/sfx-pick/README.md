# sfx-pick：给视频动作配真实音效的 Claude Code skill

> AI 听不见声音，那就借别人的耳朵、量出来的数字，再加一个"能听"的模型。

`sfx-pick` 是一个 [Claude Code](https://claude.com/claude-code) skill。用大白话说"这里加个翻页声""卡片弹出时要有个声音"，它会：

1. 先从你电脑上的音效库里找，再去 **Mixkit**、**Freesound** 搜；
2. 只留下**可以商用**的声音，下载前再去网站上核对一次许可；
3. 用 ffmpeg 量出每个声音**从哪开始响、哪一下最响、尾巴多长、刺不刺耳**；
4. 可选：用 **CLAP 模型**判断候选"听起来像不像"你要的；
5. 做成"嘀一声换下一个"的**连听 mp3**（可以盲听）让你挑；
6. 按动画代码里的**帧号自动卡点**：让声音最响的那一下正好落在动作那一帧；
7. 生成**音效清单和署名文件**，要署名的直接复制进视频简介。

主要配合 [Remotion](https://www.remotion.dev/)（用 React 写视频）使用，也能直接输出一条混好的音效轨 WAV 给任何剪辑软件。

---

## 为什么做这个

Claude 能看懂画面，却听不见声音。让它给视频配音效，常见的结果是：随手挑一个名字对得上的文件，时间凭感觉放，许可也没核对。

sfx-pick 用三样东西代替耳朵：

1. **听过的人留下的痕迹**：下载量、评分人数、点赞、上传者对录音的描述；
2. **量出来的数字**：从哪开始响、哪一下最响、尾巴多长、高频多不多；
3. **一个能"听"的模型**：CLAP 把声音和文字放到同一把尺子上比，判断"像不像"。

再把选材、核对许可、卡点、署名这些容易出错的环节都交给脚本，最后由人耳拍板。

---

## 功能一览

| 功能 | 说明 |
|---|---|
| 多来源搜索 | 本机音效库 → Mixkit → Freesound，Freesound 连不上时自动改用 Openverse |
| 许可把关 | 默认只要 CC0、Mixkit、Pixabay（都可商用、不用署名）；CC BY 要明确放行；BY-NC、Sampling+、许可不明的一律拒绝 |
| 人气排序 | Freesound 先按相关度抓 2 页，再按下载量排（避免冒出无关的热门声音）；还能按评分（评分人数不到 10 的靠后）、最短、原顺序排 |
| 测量 | 时长、起音点、最响点、尾音结束点、峰值、平均响度、5kHz 以上高频占比 |
| CLAP 语义搜索 | 按一句英文描述搜本机库；按一段参考声音（或视频里某几秒）找相似的；给网上候选的试听版打"像不像"分 |
| 连听 / 盲听 | 候选拼成一个 mp3，每个前面"嘀"一声，峰值统一到 -3dB 公平比较；盲听模式打乱顺序，答案另存 |
| 处理 | 剪掉开头空白、截短、尾巴淡出、峰值调到指定值 |
| 卡点 | 按帧号或秒数对齐起音点或最响点；宁早不晚；一行写一串重复音效；变体轮换；重复声自动加音量和音高变化；截取长录音的一段 |
| 自动提醒 | 声音太长、太密、尾音压到下一个、同一个声音反复用 |
| 交付文件 | 每个项目生成 `音效清单.json`（来源、作者、许可、哈希、测量、改动记录）和 `音效署名.md` |
| 本机库 | 下过的音效自动入库，下次先在本机找到；带索引和 CLAP 向量，增量更新 |
| 自检 | 29 项：本机 21、CLAP 3、联网 5 |

---

## 工作流程

```mermaid
flowchart LR
    A[画面里的动作<br/>帧号 + 声源] --> B[search<br/>本机 / Mixkit / Freesound]
    B --> C{要不要<br/>CLAP 打分}
    C -->|--describe| D[按像不像重排]
    C -->|不用| E[看下载量 评分 描述]
    D --> F[get<br/>核许可 下载 测量 入库]
    E --> F
    F --> G[listen<br/>连听 / 盲听]
    G --> H[人耳挑选]
    H --> I[prep<br/>剪 截 淡出 调音量]
    I --> J[place<br/>按帧号卡点]
    J --> K[Remotion 帧号表<br/>或混好的音效轨 WAV]
```

最后一关永远是**人的耳朵**。skill 要求 Claude 没听过就说没听过，不能把下载量或测量数据说成"听起来很干净"。

---

## 音效来源

| 来源 | 怎么拿 | 文件 | 人的反馈 | 许可 |
|---|---|---|---|---|
| 本机库 | 直接用 | 原样 | Pixabay 的点赞数 | 按文件夹记录 |
| [Mixkit](https://mixkit.co/free-sound-effects/) | 脚本搜索、下载 | **无损 WAV** | 无（编辑精选） | Mixkit 免费许可：可商用、不用署名；不能单独再分发文件 |
| [Freesound](https://freesound.org) | 脚本搜索网页（不用账号） | 试听版 MP3（不是原始文件） | 下载量、评分、评分人数、描述 | 每条不同，脚本只放行 CC0 和 CC BY |
| [Openverse](https://openverse.org) | 官方接口（匿名每天 200 次） | 多数指向 Freesound | 无 | 按 CC0 / BY 过滤 |
| [Pixabay](https://pixabay.com/sound-effects/) | 只走浏览器（有 Cloudflare 验证，匿名下载要过验证码）。**登录免费账号后不弹验证码**，Claude 可在浏览器里直接下；没登录就由人在清单页点下载。下载时后台自动入库 | MP3 | 点赞数 | Pixabay 内容许可：可商用、不用署名；排除登记了 YouTube Content ID 的 |
| [Kenney](https://kenney.nl/assets/category:Audio) | 整包下载（浏览器里点），解压进本机库 | OGG | 无 | CC0 |

> 仓库**只带 Kenney 的 10 个 CC0 音效包**（`素材库/音效-CC0/kenney-*`，753 个，约 18MB，每包里有原 License.txt），装上就能搜。Mixkit 和 Pixabay 的许可都不允许把音效单独再分发，或打包进工具里分发，所以不带，用的时候由脚本现搜现下（Mixkit、Freesound）或你自己下载（Pixabay）。第一次用先跑一次 `python scripts\sfx.py index` 建索引。

---

## 安装

### 需要的东西

- Claude Code
- Python 3.9+（主脚本只用标准库）
- ffmpeg 和 ffprobe（在 PATH 里，或改脚本开头的路径）
- 可选：CLAP 语义搜索需要单独的 Python 环境，见下文

### 放进 skill 目录

把整个文件夹放进项目的 `.claude/skills/`（或你的插件合集）里，新开一个 Claude Code 对话就会生效。

### 配置路径（用环境变量，不设就用默认值）

| 环境变量 | 作用 | 不设时 |
|---|---|---|
| `SFX_LIB` | 本机音效库根目录 | 本 skill 自带的 `素材库\`（已带 Kenney 10 个 CC0 音效包） |
| `FFMPEG` / `FFPROBE` | ffmpeg、ffprobe 的路径 | 用 PATH 里的 |
| `SFX_CLAP_PYTHON` | CLAP 专用环境的 python | 当前的 python |
| `HF_HOME` | CLAP 模型缓存位置（Hugging Face 的标准变量） | Hugging Face 默认位置 |
| `SFX_DOWNLOADS` | Pixabay 入库时除了系统“下载”文件夹，还要盯哪些文件夹（多个用 `;` 隔开） | 只看系统“下载”文件夹 |

本机库的目录约定：

```
素材库/
├── 音效-CC0/          # Kenney 各包、其他 CC0 音效（文件夹名决定许可）
├── 音效-Mixkit/
├── 音效-Pixabay/<类别>/
├── 音效-下载/         # skill 自动下载的，带 音效清单.json
├── 音效索引.json      # sfx.py index 生成
└── 音效向量.npz       # clap_search.py index 生成
```

文件夹里的 `来源和许可.md` 可以写一张表 `| 文件名 | 英文原名 / 类别 | 点赞 |`，索引会读它：第二列当搜索标签（中文文件名也能用英文搜到），第三列当点赞数。

### 可选：CLAP 语义搜索

```powershell
uv venv --python 3.12 <环境目录>\.venv
uv pip install --python <环境目录>\.venv\Scripts\python.exe torch --index-url https://download.pytorch.org/whl/cpu
uv pip install --python <环境目录>\.venv\Scripts\python.exe "transformers>=4.40" soundfile numpy
```

模型用 [`laion/larger_clap_general`](https://huggingface.co/laion/larger_clap_general)（Apache-2.0，约 740MB，用通用声音和音效训练）。第一次运行 `clap_search.py index` 前先下载好模型。CPU 就够用：815 个音效第一次算向量约 2 分钟，之后只算新文件。

---

## 命令速查

所有命令在 `scripts/` 下运行：`python sfx.py <命令>`。

### search：搜

```bash
python sfx.py search "paper slide" --max 1.5
python sfx.py search "pop" --describe "a soft gentle bubble pop"     # 加 CLAP 打分重排
python sfx.py search "punch" --license by --sort rating               # 放行 CC BY，按评分排
```

| 参数 | 作用 |
|---|---|
| `--src` | 来源，默认 `local,mixkit,freesound`，可加 `openverse` |
| `--license safe\|by` | `safe`（默认）= CC0 + Mixkit + Pixabay；`by` 再加 CC BY |
| `--max` / `--min` | 时长范围（秒） |
| `-n` | 每个来源显示几条 |
| `--sort` | Freesound 排序：`downloads`（默认）/ `rating` / `short` / `relevance` |
| `--describe "<英文描述>"` | 用 CLAP 给候选打分并重排，本机库再补上"听起来像"的 |
| `--urls` / `--json` | 显示试听地址 / 输出 JSON |

输出示例：

```
== freesound（3 条）
fs:136778   像 0.36   1.98s   CC0   ↓5661 ★4.7(46)   Page Turn       Turning the page. Noise gate applied...
== local（3 条）
lo:c6be03e8 像 0.31   1.03s   Pixabay   ♥127   creatorshome-turn-a-page-336933（Turn a Page / 翻页）
```

### get：下载、核对、测量、入库

```bash
python sfx.py get mk:1530 fs:464302 lo:75108f61 --to my-video/public/sfx
```

- 编号：`fs:`（Freesound）、`mk:`（Mixkit）、`ov:`（Openverse）、`lo:`（本机库）。
- Freesound 每个编号都会**回详情页重新核对许可**，不信搜索结果。
- 项目文件夹里生成 `音效清单.json` 和 `音效署名.md`。

### analyze：测量

```bash
python sfx.py analyze a.wav b.mp3
# a.wav  时长 1.094s  起音 0.03s  最响 0.355s（起音后 0.32s）  尾音到 0.45s  峰值 2.297dB  平均 -29.5dB  高频 -11.7dB
```

高频占比越接近 0 越亮（纸张沙沙、白噪声、尖锐提示音），高于 -6dB 会标"高频多"。它只是数字，不等于听感。

### listen：连听 / 盲听

```bash
python sfx.py listen a.wav b.mp3 c.ogg --out 候选连听.mp3
python sfx.py listen a.wav b.mp3 --out 盲听.mp3 --blind    # 打乱顺序，答案写进 盲听-答案.txt
```

### prep：处理

```bash
python sfx.py prep 原文件.mp3 输出.wav --max 0.6 --fade 0.08 --peak -3
```

剪掉开头空白、最长留几秒、尾巴淡出、峰值调到 -3dB。改动会记进项目的音效清单。

### place：卡点

```bash
python sfx.py place cues.json --fps 30 --mix 音效轨.wav --length 20
```

`cues.json` 示例：比如动画代码里写了 `card[i].popAt = 55 + 6*i`，就可以这样写：

```json
[
  {"frame": 55, "every": 6, "count": 5, "kind": "pop",
   "sfx": ["sfx/pop-a.mp3", "sfx/pop-b.mp3"], "note": "5 张卡片依次弹出"},
  {"frame": 100, "kind": "whoosh", "align": "peak", "sfx": "sfx/whoosh.wav", "note": "转场"},
  {"at": 4.0, "kind": "page", "sfx": "sfx/book.mp3", "from": 0.0, "len": 1.2, "note": "长录音里截一页"},
  {"at": 5.0, "kind": "impact", "sfx": "sfx/hit.mp3", "peak": -20}
]
```

| 字段 | 作用 |
|---|---|
| `frame` / `at` | 动作发生在第几帧 / 第几秒 |
| `align` | `onset`（默认，声音一开始就对上）或 `peak`（最响那一下对上，适合 whoosh、蓄力撞击） |
| `every` + `count` | 一行写一串，间隔单位和 `frame` / `at` 一样 |
| `sfx` | 文件路径；写成列表就轮流用 |
| `kind` | 按类型给起步音量（峰值 dBFS）：click/ui/pop/shutter -28，typing/whoosh/page/riser -30，notify/ding/success -26，impact -22 |
| `peak` / `db` | 手动定音量：目标峰值，或在原文件基础上加减 |
| `from` + `len` | 只用原文件的某一段（秒） |
| `vary` | 重复声的音量和音高变化，默认开启，`false` 关掉 |
| `note` | 备注 |

规则：

- **宁早不晚**：开始帧向下取整，声音最多比画面早 1 帧，绝不晚。人对"声音晚"更敏感（ITU-R BT.1359：早 45ms、晚 125ms 才能察觉）。
- 声音最响的那一下不在文件开头的，会自动提前开始播放；提前到 0 秒之前的，会把前面剪掉。
- 重复的声音自动加音量 ±1.5dB、音高 ±0.5 个半音的变化，用固定随机种子，每次结果一样。
- 输出 `cues-排好.json`，Remotion 里这样用：

  ```tsx
  <Sequence from={c.from_frame}>
    <Audio src={staticFile(c.file)} startFrom={c.trim_frames} volume={c.volume} />
  </Sequence>
  ```

  Remotion 播放时不会变调，要音高变化请用 `--mix` 输出的音效轨。

### 其他

```bash
python sfx.py audition --out 试听.html      # 把最近几次搜索做成试听网页
python sfx.py index                         # 重建本机库索引（顺带更新 CLAP 向量）
python pixabay.py plan 候选.json            # Pixabay：加候选、生成下载清单页
python pixabay.py import --watch            # 盯着下载文件夹，下来一个入库一个
python selftest.py [--online] [--no-clap]   # 自检

# CLAP（用专用环境的 python）
python clap_search.py text "a soft knock on a wooden door" -n 8
python clap_search.py ref 参考.mp4 --start 7 --dur 1.5 -n 8
python clap_search.py rank --text "crisp paper sliding" a.mp3 https://.../preview.mp3
```

CLAP 分数参考：0.3 以上一般很对路；0.2 以下说明库里没有合适的。它只能找"像的"，认不出"原来是哪个音效包里的"。

---

## 选材规则（写给 Claude 的，也适合人看）

- **先看声源对不对，再看人气。** 描述里的声源和需求不一样的，再热门也不要。
- **评分人数比平均分重要**：380 人打 4.4 分，比 6 人打 4.9 分可信。
- **描述就是"听"**：写清声源和录音设备的，能知道会听到什么；"手机录的""用嘴做的"是低保真。
- **热门不等于合适**：下载量很高的 "thud" 可能是 3 秒的电影轰鸣。
- **不是每个动作都要出声**：专业发布片连音乐在内每秒只有 1～2 个明显的点。转场默认不加声音。
- **别太照字面**：画面里有拉链就配拉链声，常被说"土"。讲解类视频里，柔和的起势声往往更好。
- **打字声要跟着字走**：每出现一个字放一下，带点随机变化，不要垫一段现成的打字录音。
- **大小要对上**：东西大、重，声音就低、慢、宽；东西小、轻，就高、快、紧。
- **每个需求给一个首选 + 两个备选**，人可以直接说"换第二个"。

---


## 不做的事

- 不推销任何付费版本。
- 不改用户的代理设置。
- **不绕过网站的人机验证**：不伪造请求头，不用伪装浏览器指纹的工具（如 curl_cffi）抓取有验证的网站，不替人点验证码。Pixabay 因此只走浏览器：登录后正常下载，或由人点。
- 不用 BY-NC、Sampling+ 或许可不明的声音。
- 不用付费的 AI 生成服务。

---

## 已知限制

- 路径目前写死在脚本里，换电脑要改（见"配置路径"）。
- Freesound 和 Mixkit 是解析网页拿数据的，网站改版后可能失效，跑 `selftest.py --online` 能及时发现。
- Freesound 下载的是试听版 MP3，不是上传者的原始文件（原始文件需要账号和 OAuth）。
- Mixkit 搜索页的时长只精确到秒，下载后才量出真实时长。
- CLAP 分数只说明"像不像这句描述"，不说明好不好听；描述要用英文。
- Pixabay 没登录时每个下载都要人过一道验证码；建议注册免费账号。
- `place` 给重复声加的音高变化只在 `--mix` 输出的音效轨里生效，Remotion 播放时只有音量变化。
- 只在 Windows 上实测过；主脚本只用 Python 标准库和 ffmpeg，理论上能跨平台，但没在 macOS / Linux 上测过。

---

## 文件结构

```
sfx-pick/
├── SKILL.md                 # 给 Claude 的使用说明（流程、选材规则、来源速查）
├── README.md                # 本文件
└── scripts/
    ├── sfx.py               # 主程序：search / get / analyze / prep / place / listen / audition / index
    ├── clap_search.py       # CLAP 语义搜索：index / text / ref / rank
    ├── pixabay.py           # Pixabay：候选清单页、下载后自动入库
    └── selftest.py          # 自检
```

---

## 借鉴与致谢

只借鉴了思路和经验，没有复制以下项目的代码。

- [thedomid/sfx-finder](https://github.com/thedomid/sfx-finder)（MIT）：用 CLAP 按描述和参考声音搜音效库。
- [Leonxlnx/earshot](https://github.com/Leonxlnx/earshot)（MIT）的动效音效研究文档：宁早不晚、重复声加变化、每秒 1～2 个重点、各类声音时长、"廉价音效"清单。
- [YildizDikme/claude-video-edit](https://github.com/YildizDikme/claude-video-edit)（MIT）：各类音效的起步音量、打字声跟着字走、转场默认不加声音。
- [appariciojunior/video-editor-skills](https://github.com/appariciojunior/video-editor-skills)：首选 + 两个备选、别太照字面配拟音。
- [bryllim/fun-sfx](https://github.com/bryllim/fun-sfx)：把"原文件取哪一段"和"放在时间线哪里"分开写。
- 模型：[LAION CLAP](https://huggingface.co/laion/larger_clap_general)（Apache-2.0）。
- 音效来源：Mixkit、Freesound 及其上传者、Openverse、Pixabay、Kenney。

---

## 许可证

（待定）
