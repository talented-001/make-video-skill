// 日更快模板的音效：按数据自动配，每个动作一声（规矩第五节：每个动作都有声音，音量压在人声下面）。
// 声音沿用《6 个 skill 怎么选》用户认可的那 8 个（sfx-pick 流程挑的，文件在 public/choose6/sfx4/）。
// 宁早不晚：按每个文件量好的起音点提前开播；4 帧内重复的只留一个，不堆在一起。
import React from 'react';
import { Audio, Sequence, random, staticFile } from 'remotion';
import type { Episode } from './types';

// 文件、对齐点（秒）、原始峰值 dB、目标峰值 dB —— 数据来自 sfx.py analyze（见 choose6v2/sfx.tsx）
const F = {
  whoosh: ['dragon-studio-simple-whoosh-382724.mp3', 0.165, 0.7, -29], // 换页横甩：Pixabay
  tick: ['impactSoft_medium_000.ogg', 0.0, 2.0, -27], // 标签、行点亮、数字停住：Kenney CC0
  flip: ['fs-84322-flipCard-wav.mp3', 0.505, -8.7, -28], // 面板里翻内容：Freesound CC0
  key: ['fs-570754-Keyboard-Press-down.mp3', 0.08, -10.5, -31], // 终端出字、评论框打字：Freesound CC0
  ding: ['dragon-studio-ding-402325.mp3', 0.02, -15.5, -27], // 打勾：Pixabay
  thud: ['impactSoft_heavy_003.ogg', 0.0, 2.0, -24], // 打叉：Kenney CC0
  click: ['matthewvakaliuk73627-mouse-click-290204.mp3', 0.04, -2.4, -28], // 金框、发送、关注、点赞：Pixabay
} as const;
type K = keyof typeof F;
type Ev = { f: number; k: K; db: number };
const FPS = 30;

export const sfxEvents = (ep: Episode, endFrom: number): Ev[] => {
  const ev: Ev[] = [];
  const add = (sec: number, k: K, db = 0) => ev.push({ f: Math.round(sec * FPS), k, db });
  ep.pages.forEach((p, i) => {
    if (i > 0) add(p.start, 'whoosh', -2);
    (p.then ?? []).forEach((t) => add(t.at + 0.2, 'flip', -3));
    (p.tags ?? []).forEach((t) => add(t.at, 'tick', -5));
    for (const b of [p.block, ...(p.then ?? []).map((t) => t.block)]) {
      if (b.kind === 'steps') b.items.forEach((it) => add(it.at, it.state === 'fail' ? 'thud' : it.state === 'ok' ? 'ding' : 'tick', it.state === 'fail' ? -5 : -4));
      if (b.kind === 'terminal') b.lines.forEach((l) => { const n = l.tone === 'cmd' ? 3 : 1; for (let j = 0; j < n; j++) add(l.at + j * 0.12, 'key', -4); });
      if (b.kind === 'stat') { add(b.at + 1.2, 'tick'); (b.checks ?? []).forEach((c) => add(c.at, 'ding', -5)); }
      if (b.kind === 'shots') b.items.forEach((it, j) => { if (j > 0 && it.at > p.start) add(it.at, 'whoosh', -5); (it.focus ?? []).forEach((fc) => add(fc.at, 'click', -3)); });
    }
  });
  // 片尾卡（时间和 brand.tsx 的 EndCard 一致）：打字、发送、关注、点赞
  const r = ep.end.reply.length, e0 = endFrom / FPS;
  for (let j = 0; j < r; j++) add(e0 + (34 + j * 4) / FPS, 'key', -4);
  add(e0 + (34 + r * 4 + 6) / FPS, 'click');
  add(e0 + (34 + r * 4 + 20) / FPS, 'click');
  add(e0 + (34 + r * 4 + 34) / FPS, 'ding', -2);
  ev.sort((a, b) => a.f - b.f);
  return ev.filter((e, i) => i === 0 || e.f - ev[i - 1].f > 4 || e.k === 'key');
};

export const DailySfx: React.FC<{ ep: Episode; endFrom: number }> = ({ ep, endFrom }) => (
  <>
    {sfxEvents(ep, endFrom).map((e, j) => {
      const [file, al, pk, tgt] = F[e.k], lead = Math.floor(al * FPS + 0.999), from = e.f - lead;
      const vary = (random(`dsfx${j}`) - 0.5) * 3, vol = Math.pow(10, (tgt - pk + e.db + vary) / 20);
      return <Sequence key={j} from={Math.max(0, from)} layout="none"><Audio src={staticFile(`choose6/sfx4/${file}`)} volume={vol} trimBefore={from < 0 ? -from : undefined} /></Sequence>;
    })}
  </>
);
