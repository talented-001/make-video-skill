---
name: sfx-pick（找音效：给动作配真实音效）
description: '找音效：给视频里的动作配真实录制的音效并卡准时间。用户说"配音效""加个音效""找个 whoosh / 点击声 / 翻页声""这里要有个声音""音效卡点"，或做视频走到加声音那一步时使用。先查本机音效库（815 个：Kenney 全部 10 个音效包、Pixabay 精选 44 个、Mixkit、Remotion），再搜 Mixkit（无损、可商用免署名）和 Freesound（有下载量和评分），能按描述或参考声音用 CLAP 模型"听"出相似的，按许可过滤、下载入库、量起音点和最响点，按动画帧号自动卡点（宁早不晚、重复声自动变化、按类型给起步音量），出"嘀一声换下一个"的连听文件（可盲听）给用户挑，并生成署名清单。'
---

# 找音效（sfx-pick）

Claude 听不见声音，所以靠三样东西代替耳朵：
1. **听过的人留下的痕迹**：下载量、评分人数、点赞、上传者对录音的描述。
2. **量出来的数**：时长、起音点、最响点、尾音长度、高频占比（脚本用 ffmpeg 测）。
3. **CLAP 模型的"像不像"分**：把声音和文字放到同一把尺子上比，能按一句描述找声音、按一段参考声音找相似的（思路来自 thedomid/sfx-finder）。分数只说明像不像描述，不说明好不好听。

最后一关永远是用户的耳朵：给用户连听文件，用户说了算。**没听过就说"没听过"**，不要把下载量、波形或测量结果说成"听起来很干净"。

脚本：`python "<本 skill 目录>\scripts\sfx.py" <命令>`（Python 自带库 + ffmpeg）。
本机音效库：默认是本 skill 自带的 `素材库\`（环境变量 `SFX_LIB` 可换），索引 `音效索引.json`、CLAP 向量 `音效向量.npz`。仓库自带的只有 Kenney 10 个包（753 个）；下面是作者本机库的样子（共 815 个），其余几类要自己攒。索引不存在时先跑 `sfx.py index`：
- `音效-CC0\`：Kenney 全部 10 个音效包（界面、UI、撞击、数码、科幻、赌场、RPG、短旋律、英文配音两套）+ Remotion 5 个，CC0。
- `音效-Pixabay\<类别>\`：11 类常用音效各 4 个（呼啸、扫过、鼠标点击、弹出、通知、叮、成功、打字、翻页、快门、撞击），按点赞挑的，搜索结果里显示 ♥ 点赞数。
- `音效-Mixkit\`：做第 1 集时下的 8 个；`音效-下载\`：这个 skill 从网上下过的（带 `音效清单.json`）。
- 往库里加了文件跑 `python sfx.py index`（顺带更新 CLAP 向量，只算新文件）。
- 改过脚本后跑 `python selftest.py`（本机 + CLAP；加 `--online` 连网站一起测）。

## 流程

### 1. 把画面写成"声音需求表"
每个要出声的动作写一行：**哪一帧/哪一秒**、**声源和材质**（纸、玻璃、木头、布、按键）、**大概多长**、要"一下就响"还是"慢慢起来"、尾巴要不要长。
- 关键词写**声源**，不写情绪：`paper slide`、`wood knock`、`soft keyboard tap`，不要 `nice transition`、`cool sound`。
- 用户的口味（做视频规矩第 7 条）：**少而轻，互相听得出区别**；不要刺耳的高频、"biu"的滑音、沙沙的白噪声转场。
- **不是每个动作都要出声**（earshot 量了 7 部专业发布片：连音乐在内每秒只有 1～2 个明显的点，没有"每个镜头切换都有声"）。重点给：揭晓、Logo、讲到的那个关键操作、段落切换。转场默认不加声，除非用户要。
- **别太"照字面"**：画面里出现拉链就配拉链声、飞机就配呼啸，常被说"土"（video-editor-skills 的教训）。讲解类视频里，柔和的起势声（不带音调的反向镲片、轻 whoosh）在切换点达到最响、比音乐低约 10dB，往往比写实拟音好。
- **打字声要跟着字走**：每出现一个字（或一组字）放一下键盘声，带一点随机变化；不要在打字动画下面垫一段现成的打字录音（"键盘声对不上字"是常见穿帮）。用 `place` 的 `every`/`count` + 变体列表做。
- **大小要对上**：画面里东西大、重 → 声音低、慢、宽；东西小、轻 → 高、快、紧。

### 2. 搜
```
python sfx.py search "paper slide" --max 1.5
```
- 默认来源顺序：本机库 → Mixkit → Freesound。`--src openverse` 是备用（Freesound 连不上时会自动用它）。
- `--license safe`（默认）只要 CC0 和 Mixkit：可商用、不用署名。`--license by` 再加上 CC BY（要署名），只有 safe 找不到合适的才用。
- `--max` 最长秒数，`-n` 每个来源几条，`--urls` 显示试听地址，`--json` 给程序读。
- `--sort`（Freesound）：`downloads`（默认：先按相关度抓 2 页再按下载量排；直接让网站按下载量排会冒出不相关的热门声音）、`rating`（评分人数不到 10 的靠后）、`short`（最短）、`relevance`（网站原顺序）。
- 本机库能用英文和中文搜（文件名、文件夹名、类别、来源和许可.md 里的英文原名）。结果按命中词数 → 点赞数排，并在各个音效包之间轮流取，不会 6 条全是同一包里的 click_001～006。
- **`--describe "<英文描述>"`**：再用 CLAP 给所有候选（本机文件、网上的试听版）打"像不像"分并按分数重排，本机库还会补上文件名里没这个词、但听起来像的（比如 Kenney 的 `impactMetal_heavy_002`）。慢 30 秒左右，候选多、拿不准时用。
  - 描述写**声音本身**：`a soft knock on a wooden door`、`crisp paper sliding on a table`、`a gentle bubble pop`；不写用途（`transition for my reel`）。
  - 分数参考：0.3 以上一般很对路；0.2 以下说明本机没有合适的，去网上找。
- **按参考声音找**（用户说"要这种声音"、或拆别人视频时想找类似的音效）：
  ```
  <CLAP 环境的 python> clap_search.py ref <音频或视频> [--start 7 --dur 1.5] -n 8
  ```
  视频直接给，`--start/--dur` 截出那一下。只能找"像的"，不能认出"原来是哪个音效包"，不要这么说。
- 只按描述搜本机库：`... clap_search.py text "<描述>" -n 8`；给一批文件或试听网址打分：`... clap_search.py rank --text "<描述>" <文件或网址>...`。

### 3. 读候选（选材规则）
- **先看声源对不对，再看人气。** 描述里的声源和需求不一样的，再热门也不要。
- **评分人数比平均分重要**：★4.4(380 人) 比 ★4.9(6 人) 可信。推荐时把数字写出来，不知道的写"无"，不编。
- **描述就是"听"**：写清了声源（"红酒瓶的软木塞"）、写了录音设备（Zoom、Sound Devices）的，知道会听到什么；"手机录的""用嘴做的"是低保真，按项目要不要这种质感判断。
- **热门不等于合适**：下载量很高的 "thud" 可能是 3 秒的电影轰鸣。先看时长，下载后再量。
- **一个动作一个声**：不要选一段里有好几下的长录音，除非能明确剪出要的那一下。
- Mixkit 没有下载量和评分，但都是编辑挑过的成品音效，而且给的是**无损 WAV**；Freesound 下下来的是**试听版 MP3**（不是原始文件）。质感接近时优先 Mixkit。

### 4. 下载 + 量
```
python sfx.py get mk:1530 fs:464302 lo:75108f61 --to <项目>\public\sfx
```
- 每个 Freesound 编号下载前都会**回详情页重新核对许可**（不信搜索结果）；BY 没加 `--license by` 会拒绝；BY-NC、Sampling+、未知许可一律拒绝。
- 文件同时存进本机库 `素材库\音效-下载\`（下次先在本机找到），项目文件夹里生成 `音效清单.json` 和 `音效署名.md`。
- 每个文件自动量：时长、**起音**（声音真正开始）、**最响**（"那一下"的位置）、尾音到哪、峰值、**高频占比**。
  - 高频占比越接近 0 越亮：纸张沙沙、白噪声、尖锐提示音偏高；闷响、低音撞击很低。高于 -6dB 会标"高频多"。用户要柔和的，同类候选里优先挑低的。这只是数字，不等于听感。
- 单独量：`python sfx.py analyze <文件>...`

### 5. 给用户挑
**每个需求给一个首选 + 两个备选**，一行一个说清是什么、数据（下载量/点赞/像不像分）、为什么选它，用户可以直接说"换第二个"（video-editor-skills 的做法，比甩一长串让人挑省事）。
```
python sfx.py listen a.wav b.mp3 c.ogg --out <作品>\候选\音效连听.mp3
```
做成"嘀一声 → 候选 1 → 嘀 → 候选 2 …"的 mp3（用户在 Claude 里点 wav 听不到），每个候选峰值统一到 -3dB，公平比较。告诉用户第几个是什么、各自的数据和你的倾向，让用户说要哪个。
- **盲听**：加 `--blind`，顺序打乱，答案写进 `<输出名>-答案.txt`，屏幕不显示。用户在两三个都不错的候选里拿不定、或想看自己是不是被名字/来源影响时用；**用户说出选哪个之前，Claude 不要打开答案文件**。

还想看更多候选：`python sfx.py audition --out <路径>\试听.html` 把最近几次搜索做成试听网页（用户自己打开，不要替用户打开）。

### 6. 处理
```
python sfx.py prep 原文件 输出.wav --max 0.6 --fade 0.08 --peak -3
```
剪掉开头空白、截到最长几秒、尾巴淡出、峰值调到 -3dB。原文件在项目音效清单里的，改动会自动记进清单和署名表。

### 7. 卡点（让"那一下"落在动作那一帧）
写一个 `cues.json`（帧号直接从动画代码里来，比如 `card[i].popAt = 55 + 6*i`）：
```json
[
 {"frame": 55, "every": 6, "count": 5, "kind": "pop", "sfx": ["sfx/pop-a.mp3", "sfx/pop-b.mp3"], "note": "5 张卡片依次弹出"},
 {"frame": 100, "kind": "whoosh", "align": "peak", "sfx": "sfx/mk-1490.wav", "note": "转场"},
 {"at": 4.0, "kind": "page", "sfx": "sfx/book-page-turn.mp3", "from": 0.0, "len": 1.2, "note": "从 9 秒长录音里截一页"},
 {"at": 5.0, "kind": "impact", "sfx": "sfx/hit.mp3", "peak": -20}
]
```
```
python sfx.py place cues.json --fps 30 [--mix 音效轨.wav --length 视频秒数]
```
字段：
- `frame`（帧）或 `at`（秒）：动作那一刻。`align: onset`（默认）：声音一开始就对上，适合点击、弹出、落地；`align: peak`：最响那一下对上，适合有"起势"的声音（whoosh、纸滑过去、蓄力撞击）。
- `every` + `count`：一条写出一串（单位跟 frame/at 一样）。`sfx` 写成列表就轮流用。**重复出现的声音自动加一点变化**（音量 ±1.5dB、音高 ±0.5 个半音），不像机关枪；`"vary": false` 关掉。
- `from` + `len`（秒）：只用长录音里的一段，截出来存在 cues.json 旁的 `片段\`。
- 音量：`kind` 给起步音量（峰值）：click/ui/pop/shutter -28、typing/whoosh/page/riser -30、notify/ding/success -26、impact -22（来自 claude-video-edit 用户实测：-32 听不见、-28 合适；earshot：撞击最响、界面声比音乐低 10～15dB）。要定死就写 `peak`（目标峰值 dBFS），或 `db`（在原文件上加减）。都只是起点，**用户的耳朵说了算**。

规则：
- **宁早不晚**：开始帧向下取整，声音最多比画面早 1 帧、绝不晚（人对"声音晚"比"声音早"敏感得多：早 45ms 或晚 125ms 就察觉，earshot 引 ITU-R BT.1359）。输出里的"早 x ms"就是提前量。
- 起音点/最响点不在文件开头的会自动提前开播；提前到 0 秒之前的，会把前面剪掉。
- 自动提醒：某类声音太长（如 click 超过 0.3 秒，建议 `prep --max` 或 `from/len`）、2 秒内超过 4 组（太密）、尾音压到下一个同类声音、同一个声音单独用了 3 次以上（换变体）。提醒要处理或跟用户说明，不要无视。
- 输出 `cues-排好.json`：Remotion 里用 `<Sequence from={from_frame}><Audio src={staticFile(...)} startFrom={trim_frames} volume={volume} /></Sequence>`（Remotion 不变调，只有音量变化）。
- 或者 `--mix` 直接混成一条音效轨 WAV（带音高变化），再交给做视频 skill 的 `mix_music.py` 和配音、配乐一起混。成片响度 -14 LUFS 左右、峰值不超过 -1dB。

### 8. 交付
- 音效文件、`音效清单.json`、`音效署名.md` 随项目保存，不能只引用网址。
- 有 BY 的：把 `音效署名.md` 里"需要署名"那几行放进视频简介或片尾，并提醒用户。
- 说清楚哪些是测出来的、哪些是用户亲耳听过定的；没听过的地方列出时间点，请用户重点听（和音乐一起听、用手机外放听）。

## 来源速查（2026-11-22 实测）
| 来源 | 怎么拿 | 许可 |
|---|---|---|
| 本机库 | 直接用 | CC0 / Mixkit / Pixabay（见各文件夹的 License.txt、来源和许可.md） |
| Mixkit | 脚本搜索、下 WAV | Mixkit 音效免费许可：可商用、可发抖音、不用署名；**不能单独再分发音效文件、不能放进工具或模板里分发、不能登记版权识别系统** |
| Freesound | 脚本搜索（网页，不用账号），下试听版 MP3 | 每条不同，脚本只放行 CC0 和（加 `--license by` 时）CC BY |
| Openverse | 官方接口，匿名每分钟 20 次、每天 200 次 | 按 CC0/BY 过滤 |
| Pixabay | 只走浏览器，见下面"Pixabay 怎么下" | Pixabay 内容许可：可商用不用署名，不能原样单独分发；只挑 `hasYoutubeContentId` 为假的（登记过的会被平台判版权） |
| Kenney | 整包 CC0。要用自带浏览器打开 kenney.nl 的包页面点下载（命令行请求会被拒），文件进系统“下载”文件夹，解压到 `素材库\音效-CC0\kenney-<包名>\`，再跑 `index`。**音效类的 10 个包 2026-11-22 已全部下好**；Kenney 出新音效包时再照这个办法补 | CC0 |

往本机库加了文件就跑一次 `python sfx.py index`。

## Pixabay 怎么下
Pixabay 有 Cloudflare 验证（命令行 403）；**匿名下载还要过验证码**，下载页写着"注册用户不弹验证码"。所以：
1. **挑候选**：用 `preview_start` 在自带浏览器打开 `https://pixabay.com/sound-effects/search/<词>/`。浏览器面板要显示出来（隐藏时用 `show_pane` 打开），Cloudflare 才会自动过。读页面自带的数据：
   ```js
   window.__BOOTSTRAP__.page.results.slice(0,12).map(x=>({id:x.id,title:x.name,likes:x.likeCount,href:x.href,
     cid:x.hasYoutubeContentId,ai:x.isAiGenerated,user:x.user.username}))
   ```
   每类按点赞挑几个，加上 `cat`（如 `"弹出 pop"`）写成 JSON，跑 `python pixabay.py plan 候选.json`（会自动去掉 Content ID 和 AI 生成的，生成 `素材库\音效-Pixabay\待下载清单.html`，只列还没入库的）。**不要**在页面里用 fetch 批量请求 Pixabay（会被权限拦，也像在绕验证）。
2. **下载**（看用户有没有登录 Pixabay）：
   - **自带浏览器已登录 Pixabay**：Claude 自己 `navigate` 到每个音效的下载地址 `https://pixabay.com/sound-effects/download/id-<编号>.mp3`，一个一个来、间隔几秒，文件进系统"下载"文件夹。出现验证码就停下，告诉用户（不要替用户点验证码）。只下这个项目要用的，不要整类批量扒。
   - **没登录**：用默认浏览器打开清单页给用户。用户在自己的浏览器里登录了 Pixabay，就点页面上的"全部依次下载"（每 4 秒一个）；没登录就逐个点蓝色"下载"，每个过一道验证码。建议用户注册个免费账号，以后就不用再点了。
3. **入库**：开始下载的同时，在后台跑 `python pixabay.py import --watch`（`run_in_background`），它盯着系统"下载"文件夹（和环境变量 `SFX_DOWNLOADS` 里的文件夹），下来一个挪进 `音效-Pixabay\<类别>\` 一个，多下的 "(1)" 副本直接删，全部到齐或 30 分钟后自己停，再写来源和许可、重建索引。用户不用回来说"下好了"。
4. `python pixabay.py status` 看还缺哪些。

## 不做的事
- 不推销任何付费版本，不引导用户付款、加微信。
- 不改用户的代理软件设置。Freesound 超时就说明情况，换 Mixkit/本机库/Openverse。
- 不绕过网站的人机验证，不伪造请求头去拿下载链接，不用伪装浏览器指纹的工具（如 curl_cffi）去抓 Pixabay（sxhzju/sfx 这么做，我们不学）。
- 不用 BY-NC、Sampling+、许可不明的声音。
- 不用要花钱的生成服务（ElevenLabs、Epidemic Sound 等）；本地 AI 生成音效以后有需要再说。

## 借鉴来源（2026-11-22 查过 GitHub 上同类 skill）
- thedomid/sfx-finder（MIT）：CLAP 按描述/参考声音搜本机库 → `clap_search.py`。我们多做了"下载前给网上候选的试听版打分"。
- Leonxlnx/earshot（MIT）的 `docs/motion-sfx-techniques.md`：宁早不晚、重复声加变化、每秒 1～2 个重点、各类声音时长、"廉价音效"清单。
- YildizDikme/claude-video-edit（MIT）的 `reference/audio.md`：各类音效的起步音量、打字声跟着字走、转场默认不加声。
- appariciojunior/video-editor-skills 的 `music-and-sound`：首选 + 两个备选、别太照字面配拟音、对齐声音里事件发生的点。
- bryllim/fun-sfx：音效表里把"原文件取哪一段"和"放在时间线哪里"分开写 → `from`/`len`。
