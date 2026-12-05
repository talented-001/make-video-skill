// 日更样片：OpenMotion 实测（2026-12-03 第二版稿，方案 1 结果型）。布景：金线网格。
// 示例：作者的一条日更（截图、配音文件不在仓库里，照着它写你自己的一条）。LINES = 念稿-纯文字.txt
// 所有动作时间都写成 S(第几段, 段内比例)，配音后把 TIMINGS 换成 timings.json 的真实值即可，不用逐个改。
// 屏幕上的报错、数字、文件名全部照抄实测；参考片是别人的作品，画面里不放。
import type { Episode } from '../types';
import { estimate, makeSeg, subsByChars, type SegTime } from '../timing';

export const LINES = [
  '我用 OpenMotion，照着一条别人的视频，复刻了一条介绍我自己 skill 的片子。版式和动效学它的，内容全换成我的。它还会自己挑毛病，这个一会儿说。',
  '先说清楚，画面还是 AI 照着参考片一点点写的。OpenMotion 管后面的事：每改一次存一个版本，编辑器里能接着改，导出的时候还会自动检查。',
  '这个检查真有用。第一版做完，它一下查出 4 个问题：标签字溢出了，浅色字看不清，字幕停的时间太短，还有 3 秒画面不动。我让 AI 改了一轮，就过了。导出加检查，一共 28 秒。',
  '不过有三件事你要知道。软件免费，但配音、配乐、生图要接付费服务。默认安装会连它的云端，素材会传上去，想留在本机，就装它的正式版。还有，安装有两个坑，我都踩过了。',
  '我的看法：做讲解、做展示这类片子，它挺好用；想要配音配乐，就要另外花钱。',
  '需要安装地址和踩坑记录的，评论区回复“复刻”。你最想用它复刻哪条视频？评论区告诉我。觉得有用，点个关注。',
];

/** 配音的真实时间（timings.json）；null 时按字数估 */
const TIMINGS: SegTime[] | null = null;
const T = TIMINGS ?? estimate(LINES);
const S = makeSeg(T);
/** 页的边界：每段开口前 0.15 秒换页 */
const P = (i: number) => (i === 0 ? 0 : S(i, 0) - 0.15);
/** 最后一段里“需要安装地址……回复复刻”这句占多少（按字数），之后接片尾卡 */
const CTA = 0.42;

export const openmotion: Episode = {
  skin: 'gridline',
  asset: 'openmotion',
  pages: [
    {
      kicker: '实测',
      title: '用 [[OpenMotion]] 复刻一条视频',
      start: P(0),
      end: P(1),
      block: {
        kind: 'shots',
        items: [
          { at: -1, src: 'mine-4.jpg', label: '我的复刻 · 第 1 页', focus: [{ at: S(0, 0.2), x: 0.05, y: 0.08, w: 0.6, h: 0.13, note: '标题换成我的' }] },
          { at: S(0, 0.42), src: 'mine-12.jpg', label: '第 2 页', focus: [{ at: S(0, 0.55), x: 0.05, y: 0.23, w: 0.62, h: 0.55, note: '真实的镜头表' }] },
          { at: S(0, 0.72), src: 'mine-24.jpg', label: '第 3 页', focus: [{ at: S(0, 0.82), x: 0.05, y: 0.23, w: 0.89, h: 0.47, note: '真实的总结' }] },
        ],
      },
      tags: [
        { at: S(0, 0.12), text: '照着参考片学', small: '版式、动效' },
        { at: S(0, 0.5), text: '内容全换成我的', small: '真实截图和数据' },
        { at: S(0, 0.8), text: '还会自己挑毛病', small: '后面细说' },
      ],
      note: '参考片是别人的作品，这里不放',
    },
    {
      kicker: '它是什么',
      title: '画面 AI 写，[[它管后面的事]]',
      start: P(1),
      end: P(2),
      // “画面还是 AI 写的”这句一开口，就放项目里 AI 写的真实文件（字节数是导出那一版的实测值）
      block: {
        kind: 'terminal',
        title: '我的项目文件（实测）',
        lines: [
          { at: S(1, 0.04), text: 'index.html             FILE_INDEX 字节' },
          { at: S(1, 0.09), text: 'compositions\\p1.html   FILE_P1 字节' },
          { at: S(1, 0.14), text: 'compositions\\p2.html   FILE_P2 字节' },
          { at: S(1, 0.19), text: 'compositions\\p3.html   FILE_P3 字节' },
          { at: S(1, 0.26), text: '# AI 写的网页动画，一页一个文件，记事本也能改', tone: 'dim' },
        ],
      },
      then: [
        {
          at: S(1, 0.36),
          block: {
            kind: 'steps',
            title: '它管的是后面这些',
            items: [
              { at: S(1, 0.52), text: '每改一次存一个版本', note: '这条我改到了第 7 版' },
              { at: S(1, 0.7), text: '编辑器里接着改', note: '时间线、文字、素材' },
              { at: S(1, 0.86), text: '导出时自动检查', note: '编码、尺寸、时长……' },
            ],
          },
        },
      ],
      tags: [
        { at: S(1, 0.02), text: '作者 nexu-io', small: 'Apache-2.0 开源 · 可以商用' },
        { at: S(1, 0.16), text: 'HyperFrames 引擎', small: '画面是网页动画' },
      ],
    },
    {
      kicker: '检查',
      title: '它会自己[[挑毛病]]',
      start: P(2),
      end: P(3),
      block: {
        kind: 'terminal',
        title: '第一版 · 自带检查',
        lines: [
          { at: S(2, 0.0), text: 'hyperframes check --json', tone: 'cmd' },
          { at: S(2, 0.06), text: 'check: craft 1/216 … 216/216', tone: 'dim' },
          { at: S(2, 0.12), text: '"ok": false', tone: 'err' },
          { at: S(2, 0.17), text: '# 第一版没通过', tone: 'dim' },
        ],
      },
      then: [
        {
          at: S(2, 0.22),
          block: {
            kind: 'steps',
            title: '画面上的问题',
            items: [
              { at: S(2, 0.27), text: '标签文字溢出框外', state: 'fail' },
              { at: S(2, 0.38), text: '浅色字对比度只有 1.22 : 1', state: 'fail' },
            ],
          },
        },
        {
          at: S(2, 0.47),
          block: {
            kind: 'steps',
            title: '节奏上的问题',
            items: [
              { at: S(2, 0.5), text: '字幕停留 1.6 秒，不够读完', state: 'fail' },
              { at: S(2, 0.6), text: '14–17 秒画面不动', state: 'fail' },
            ],
          },
        },
        {
          at: S(2, 0.69),
          block: {
            kind: 'terminal',
            title: '改一轮后 · 再检查',
            lines: [
              { at: S(2, 0.71), text: 'hyperframes check --json', tone: 'cmd' },
              { at: S(2, 0.76), text: '"ok": true', tone: 'ok' },
            ],
          },
        },
        {
          at: S(2, 0.83),
          block: { kind: 'stat', at: S(2, 0.84), value: 27.9, decimals: 1, unit: '秒', label: '27 秒的片 · 从导出到校验完' },
        },
      ],
      tags: [
        { at: S(2, 0.06), text: '自带检查', small: 'hyperframes check' },
        { at: S(2, 0.2), text: '第一版', small: '检查没通过' },
        { at: S(2, 0.76), text: '改了 1 轮', small: '检查通过' },
      ],
      note: '导出用时只是这台电脑（RTX 5070 Ti 笔记本）的速度',
    },
    {
      kicker: '要知道',
      title: '三件事，[[装之前知道]]',
      start: P(3),
      end: P(4),
      block: {
        kind: 'steps',
        title: '第一件：花不花钱',
        items: [
          { at: S(3, 0.14), text: '软件免费', note: '写画面用你自己的 AI', state: 'ok' },
          { at: S(3, 0.26), text: '配音、配乐、生图：要接付费服务', state: 'warn' },
        ],
      },
      then: [
        {
          at: S(3, 0.4),
          block: {
            kind: 'steps',
            title: '第二件：素材放哪',
            items: [
              { at: S(3, 0.44), text: '默认安装连它的云端，素材会上传', state: 'warn' },
              { at: S(3, 0.6), text: '想留在本机：装 npm 正式版', state: 'ok' },
            ],
          },
        },
        {
          at: S(3, 0.72),
          block: {
            kind: 'steps',
            title: '第三件：安装',
            items: [
              { at: S(3, 0.76), text: '两个坑，我都踩过了', note: '源码要数据库 · 浏览器装不上', state: 'warn' },
              { at: S(3, 0.88), text: '使用数据上报默认开着', note: 'OPENMOTION_TELEMETRY=0 关掉', state: 'warn' },
            ],
          },
        },
      ],
      tags: [
        { at: S(3, 0.16), text: '钱', small: '软件免费 · 生成付费' },
        { at: S(3, 0.46), text: '素材', small: '默认会上传云端' },
        { at: S(3, 0.78), text: '安装', small: '两个坑 · 上报默认开' },
      ],
    },
    {
      kicker: '结论',
      title: '我的[[看法]]',
      start: P(4),
      end: P(5),
      block: {
        kind: 'shots',
        // 用复刻出的讲解页当例子：版式、截图卡、标签都是讲解片常用的
        items: [{ at: S(4, 0.02), src: 'mine-4.jpg', label: '我复刻出的讲解页', focus: [{ at: S(4, 0.22), x: 0.05, y: 0.23, w: 0.71, h: 0.55, note: '截图 + 标签：讲解、展示正合适' }] }],
      },
      then: [
        {
          at: S(4, 0.55),
          block: {
            kind: 'steps',
            items: [
              { at: S(4, 0.57), text: '做讲解、做展示这类片子：挺好用', state: 'ok' },
              { at: S(4, 0.66), text: '想要配音配乐：另外花钱', state: 'warn' },
            ],
          },
        },
      ],
      tags: [
        { at: S(4, 0.3), text: '挺好用', small: '讲解、展示类' },
        { at: S(4, 0.68), text: '另外花钱', small: '要配音配乐时' },
      ],
    },
    {
      kicker: '要地址',
      title: '评论区回复[[“复刻”]]',
      start: P(5),
      end: S(5, CTA) - 0.15,
      block: {
        kind: 'steps',
        title: '置顶评论里有',
        items: [
          { at: S(5, 0.05), text: '安装地址和命令', note: '本机正式版，不传云端' },
          { at: S(5, 0.15), text: '两个坑的绕法', note: '源码要数据库 · 浏览器装不上' },
          { at: S(5, 0.25), text: '关掉使用数据上报的设置' },
        ],
      },
      tags: [
        { at: S(5, 0.08), text: '回复“复刻”', small: '去置顶评论里找' },
        { at: S(5, 0.2), text: '只写仓库名', small: '外链容易被折叠' },
      ],
    },
  ],
  subs: subsByChars(LINES, T),
  end: { question: '你最想用它复刻[[哪条视频]]？', reply: '复刻', len: (T[5].b - T[5].a) * (1 - CTA) + 1.2 },
};
