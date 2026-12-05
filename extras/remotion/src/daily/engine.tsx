// 日更快模板的引擎：读一条视频的数据（episodes/*.ts），排页、转场、标签、字幕、角标、片尾卡。
// 每条只换数据文件和布景，这里不用改。
import React from 'react';
import { AbsoluteFill, Audio, Easing, Sequence, interpolate, staticFile, useCurrentFrame } from 'remotion';
import { B, Bug, EndCard, Gold, NUM, SANS, SERIF, Subtitle, useShell } from '../brand/brand';
import { BlockView, LiveSweep } from './blocks';
import { SKINS } from './skins';
import { DailySfx } from './sfx';
import type { Episode, Page, Tag } from './types';

const FPS = 30;
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
/** 转场时长（秒）：离场和进场各占一半，跨在两页交界上 */
const TR = 0.5;
const END_LEN = 150; // 片尾卡 5 秒

export const episodeFrames = (ep: Episode) => Math.round(ep.pages[ep.pages.length - 1].end * FPS) + Math.max(END_LEN, Math.round((ep.end.len ?? 0) * FPS));

// 版式（以 1920×1080 为基准，乘 k）
const L = { x: 120, top: 70, titleY: 120, panelX: 120, panelY: 290, panelW: 1160, panelH: 610, tagX: 1340, tagW: 460 };

const Tags: React.FC<{ tags: Tag[]; x: number }> = ({ tags, x }) => {
  const f = useCurrentFrame();
  const { k } = useShell();
  return (
    <>
      {tags.map((t, i) => {
        const a = interpolate(f, [t.at * FPS, t.at * FPS + 12], [0, 1], { ...clamp, easing: OUT });
        if (a <= 0) return null;
        const newest = tags.filter((n) => f >= n.at * FPS).length - 1 === i;
        return (
          <div key={i} style={{ position: 'absolute', left: x * k, top: (L.panelY + i * 150) * k, width: L.tagW * k, height: 128 * k, translate: `${(1 - a) * 60 * k}px 0px`, scale: String(0.9 + 0.1 * a), opacity: a, display: 'flex', alignItems: 'center' }}>
            <div style={{ position: 'absolute', inset: 0, background: newest ? 'rgba(233,201,139,.12)' : 'rgba(244,239,230,.04)', border: `1px solid ${newest ? B.gold : B.line}` }} />
            <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: 6 * k, background: B.gold, opacity: newest ? 1 : 0.4 }} />
            {newest && <LiveSweep from={t.at * FPS} />}
            <div style={{ position: 'relative', paddingLeft: 34 * k }}>
              <div style={{ fontFamily: SANS, fontWeight: 800, fontSize: 40 * k, color: B.ink, whiteSpace: 'nowrap' }}>{t.text}</div>
              {t.small && <div style={{ fontFamily: SANS, fontSize: 28 * k, color: B.ink2, marginTop: 4 * k, whiteSpace: 'nowrap' }}>{t.small}</div>}
            </div>
          </div>
        );
      })}
    </>
  );
};

/** 一页：标题进出、面板 + 标签整体按布景转场 */
const PageView: React.FC<{ ep: Episode; page: Page; idx: number }> = ({ ep, page, idx }) => {
  const f = useCurrentFrame();
  const { k } = useShell();
  const skin = SKINS[ep.skin];
  const s = page.start * FPS, e = page.end * FPS, half = (TR / 2) * FPS;
  const first = idx === 0, last = idx === ep.pages.length - 1;
  // 进场：第一页不进场（第一帧就是成品），其余在 start 前后各半个转场时间里进
  const pin = first ? 1 : interpolate(f, [s - half, s + half], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  // 离场：最后一页由片尾卡盖上，不甩
  const pout = last ? 0 : interpolate(f, [e - half, e + half], [0, 1], { ...clamp, easing: Easing.in(Easing.cubic) });
  if (f < s - half || f > e + half) return null;
  const moveStyle = pout > 0 ? skin.move(pout, -1, k) : skin.move(pin, 1, k);
  // 标题：上一页标题往上抽走，新标题从左到右写出来
  const tIn = first ? 1 : interpolate(f, [s, s + 14], [0, 1], { ...clamp, easing: OUT });
  // 旧标题在交界前半个转场里抽走，新标题交界后才写，两个不重叠
  const tOut = last ? 0 : interpolate(f, [e - half, e], [0, 1], { ...clamp, easing: Easing.in(Easing.cubic) });
  // 没有标签的页，面板占满整行，右边不留空
  const hasTags = !!page.tags?.length;
  const pw = hasTags ? L.panelW : L.tagX + L.tagW - L.panelX;
  // 有标签的页：面板每换一次内容，跟标签栏左右对调一次（同一布局不超过 6 秒）
  const swaps = (page.then ?? []).reduce((acc, t) => acc + interpolate(f, [t.at * FPS, t.at * FPS + 16], [0, 1], { ...clamp, easing: Easing.inOut(Easing.cubic) }), 0);
  const side = hasTags ? (Math.floor(swaps) % 2 === 0 ? swaps % 1 : 1 - (swaps % 1)) : 0;
  const panelX = L.panelX + side * (L.tagX + L.tagW - L.panelX - pw);
  const tagX = L.tagX + side * (L.panelX - L.tagX);
  const n = String(idx + 1).padStart(2, '0'), total = String(ep.pages.length).padStart(2, '0');
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: L.x * k, top: L.top * k, display: 'flex', alignItems: 'center', gap: 18 * k, opacity: tIn * (1 - tOut), translate: `0px ${-tOut * 30 * k}px` }}>
        <span style={{ fontFamily: NUM, fontWeight: 700, fontSize: 30 * k, color: B.gold, letterSpacing: 3 * k }}>{n}<span style={{ color: B.ink3 }}> / {total}</span></span>
        <div style={{ width: 40 * k * tIn, height: 1.5 * k, background: B.gold }} />
        <span style={{ fontFamily: SANS, fontWeight: 600, fontSize: 30 * k, color: B.ink2, letterSpacing: 2 * k }}>{page.kicker}</span>
      </div>
      <div style={{ position: 'absolute', left: L.x * k, top: L.titleY * k, fontFamily: SERIF, fontWeight: 800, fontSize: 84 * k, lineHeight: 1.2, letterSpacing: 2 * k, color: B.ink, whiteSpace: 'nowrap', clipPath: `inset(0 ${(1 - tIn) * 100}% 0 0)`, translate: `0px ${-tOut * 80 * k}px`, opacity: 1 - tOut }}>
        <Gold s={page.title} />
      </div>
      <div style={{ position: 'absolute', inset: 0, ...moveStyle }}>
        {/* 标签先画、面板后画：两边对调时标签从面板后面过去 */}
        {page.tags && <Tags tags={page.tags} x={tagX} />}
        <skin.Panel x={panelX * k} y={L.panelY * k} w={pw * k} h={L.panelH * k} label={blockLabel(page)}>
          <Blocks page={page} asset={ep.asset} w={pw * k} h={L.panelH * k} />
        </skin.Panel>
        {page.note && <div style={{ position: 'absolute', left: panelX * k, top: (L.panelY + L.panelH + 16) * k, fontFamily: SANS, fontSize: 28 * k, color: B.ink2 }}>{page.note}</div>}
      </div>
    </AbsoluteFill>
  );
};

/** 面板里的画面块：到点换下一个，旧的向上翻走、新的从下面翻上来（0.4 秒） */
const SWAP = 12;
const Blocks: React.FC<{ page: Page; asset: string; w: number; h: number }> = ({ page, asset, w, h }) => {
  const f = useCurrentFrame();
  const list = [{ at: -1e3, block: page.block }, ...(page.then ?? [])];
  return (
    <>
      {list.map((b, i) => {
        const from = b.at * FPS, next = list[i + 1] ? list[i + 1].at * FPS : Infinity;
        if (f < from || f > next + SWAP) return null;
        // 旧的在前半段翻走，新的后半段才翻上来，两层字不叠
        const pin = i === 0 ? 1 : interpolate(f, [from + SWAP / 2, from + SWAP], [0, 1], { ...clamp, easing: OUT });
        const pout = Number.isFinite(next) ? interpolate(f, [next, next + SWAP / 2], [0, 1], { ...clamp, easing: Easing.in(Easing.cubic) }) : 0;
        if (pout >= 1 || pin <= 0) return null;
        const y = (1 - pin) * h * 0.6 - pout * h * 0.6;
        const rx = (1 - pin) * -55 + pout * 55;
        return (
          <div key={i} style={{ position: 'absolute', inset: 0, translate: `0px ${y}px`, transform: `perspective(${2000}px) rotateX(${rx}deg)`, transformOrigin: pout > 0 ? 'center top' : 'center bottom' }}>
            <BlockView block={b.block} asset={asset} w={w} h={h} />
          </div>
        );
      })}
    </>
  );
};

const blockLabel = (p: Page) => {
  const b = p.block;
  if (b.kind === 'terminal') return undefined; // 终端自己有标题栏
  if (b.kind === 'shots') return b.items[0]?.label ? undefined : '实拍截图';
  return undefined;
};

export const Daily: React.FC<{ ep: Episode }> = ({ ep }) => {
  const f = useCurrentFrame();
  const skin = SKINS[ep.skin];
  const endFrom = Math.round(ep.pages[ep.pages.length - 1].end * FPS);
  const t = f / FPS;
  const sub = ep.subs.find((x) => t >= x.a && t < x.b);
  return (
    <AbsoluteFill style={{ background: B.bg }}>
      <skin.Backdrop />
      {ep.pages.map((p, i) => <PageView key={i} ep={ep} page={p} idx={i} />)}
      <EndCard from={endFrom} question={ep.end.question} reply={ep.end.reply} replyHint={ep.end.replyHint} />
      {/* 字幕在片尾卡上面一层：结尾那几句配音也要有字幕 */}
      <Subtitle text={f >= endFrom && sub && ep.end.question.replace(/\[\[|\]\]/g, '').includes(sub.text.replace(/[？?]$/, '')) ? null : (sub?.text ?? null)} />
      <Bug from={-30} />
      <DailySfx ep={ep} endFrom={endFrom} />
      {ep.voice && <Sequence from={Math.round(ep.voice.at * FPS)} layout="none"><Audio src={staticFile(ep.voice.src)} /></Sequence>}
    </AbsoluteFill>
  );
};
