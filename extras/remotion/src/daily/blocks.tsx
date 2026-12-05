// 画面块：每页面板里放一种。全部按整片时间（秒）到点出动作，保证两三秒内就有新动作。
import React from 'react';
import { Easing, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';
import { B, SANS, SERIF, NUM, useShell } from '../brand/brand';
import { MONO } from './skins';
import type { Block, ShotItem, StepItem, TermLine } from './types';

const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
const OUT = Easing.bezier(0.16, 1, 0.3, 1);
const FPS = 30;
/** 某个时刻（秒）开始、持续 d 秒的 0→1 进度 */
const useP = () => {
  const f = useCurrentFrame();
  return (at: number, d = 0.5, e = OUT) => interpolate(f, [at * FPS, (at + d) * FPS], [0, 1], { ...clamp, easing: e });
};

// ── 截图卡：一张张叠上来，到点画金框 ─────────────────────────────
const Shots: React.FC<{ items: ShotItem[]; asset: string; w: number; h: number }> = ({ items, asset, w, h }) => {
  const p = useP();
  const { k } = useShell();
  const pad = 36 * k;
  return (
    <>
      {items.map((it, i) => {
        const a = p(it.at, 0.6);
        if (a <= 0) return null;
        const later = items.slice(i + 1).filter((n) => p(n.at, 0.6) > 0).length; // 上面又压了几张
        const back = Math.min(later, 2);
        const iw = w - pad * 2, ih = h - pad * 2;
        // 图片按比例放进卡里（不裁），金框按图片实际显示的位置算
        const ar = it.aspect ?? 4 / 3;
        const imW = iw / ih > ar ? ih * ar : iw, imH = iw / ih > ar ? ih : iw / ar;
        const ox = (iw - imW) / 2, oy = (ih - imH) / 2;
        // 出来后 4 秒内慢慢推近 6%，然后停住（每张只推一次，规矩：推了停 3 秒以上）。图和金框一起推
        const z = 1 + 0.06 * p(it.at + 0.6, 4, Easing.inOut(Easing.sin));
        return (
          <div key={i} style={{ position: 'absolute', left: pad, top: pad, width: iw, height: ih, translate: `${(1 - a) * 120 * k - back * 22 * k}px ${-back * 22 * k}px`, scale: String(1 - back * 0.04), filter: back ? `brightness(${1 - back * 0.35})` : undefined, transformOrigin: 'top left' }}>
            <div style={{ position: 'absolute', inset: 0, borderRadius: 10 * k, overflow: 'hidden', background: '#050608', boxShadow: '0 20px 50px rgba(0,0,0,.7)', border: `1px solid ${B.line}`, clipPath: `inset(0 ${(1 - a) * 100}% 0 0 round ${10 * k}px)` }}>
              <div style={{ position: 'absolute', inset: 0, scale: String(z) }}>
                <Img src={staticFile(`daily/${asset}/${it.src}`)} style={{ position: 'absolute', left: ox, top: oy, width: imW, height: imH }} />
                {(it.focus ?? []).map((fc, j) => {
                  const d = p(fc.at, 0.45);
                  if (d <= 0) return null;
                  const fx = ox + fc.x * imW, fy = oy + fc.y * imH, fw = fc.w * imW, fh = fc.h * imH;
                  return (
                    <React.Fragment key={j}>
                      <div style={{ position: 'absolute', left: fx, top: fy, width: fw, height: fh, border: `${3 * k}px solid ${B.gold}`, borderRadius: 6 * k, clipPath: `inset(0 ${(1 - d) * 100}% ${(1 - d) * 100}% 0)`, boxShadow: `0 0 ${24 * k}px rgba(233,201,139,.5), inset 0 0 ${24 * k}px rgba(233,201,139,.25)` }} />
                      {/* 小标签放在框外（下面放得下就放下面，否则放上面），不挡住框里要看的东西 */}
                      {fc.note && <div style={{ position: 'absolute', left: fx, top: fy + fh + 60 * k < oy + imH ? fy + fh + 10 * k : fy - 52 * k, padding: `${4 * k}px ${12 * k}px`, background: B.gold, color: B.bg, fontFamily: SANS, fontWeight: 800, fontSize: 28 * k, borderRadius: 4 * k, opacity: d, whiteSpace: 'nowrap' }}>{fc.note}</div>}
                    </React.Fragment>
                  );
                })}
              </div>
            </div>
            {it.label && (
              // 截图说明放在卡片上沿外面（面板留白里），不压截图里的字和落款
              <div style={{ position: 'absolute', left: 0, top: -35 * k, padding: `${3 * k}px ${12 * k}px`, lineHeight: 1, borderRadius: 4 * k, background: B.bg, border: `1px solid ${B.gold}`, fontFamily: SANS, fontWeight: 700, fontSize: 28 * k, color: B.gold, opacity: a }}>{it.label}</div>
            )}
          </div>
        );
      })}
    </>
  );
};

// ── 终端：逐字打出 ─────────────────────────────────────────────
const TONE: Record<NonNullable<TermLine['tone']>, string> = { plain: B.ink, err: '#ff7b72', ok: '#7ee2a8', dim: B.ink3, cmd: B.gold };
const Terminal: React.FC<{ title: string; lines: TermLine[]; w: number; h: number }> = ({ title, lines, w }) => {
  const f = useCurrentFrame();
  const { k } = useShell();
  const shown = lines.filter((l) => f >= l.at * FPS);
  const last = shown.length - 1;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ height: 56 * k, display: 'flex', alignItems: 'center', gap: 12 * k, paddingLeft: 26 * k, borderBottom: `1px solid ${B.line}` }}>
        {['#ff5f57', '#febc2e', '#28c840'].map((c) => <div key={c} style={{ width: 14 * k, height: 14 * k, borderRadius: 99, background: c, opacity: 0.8 }} />)}
        <span style={{ marginLeft: 14 * k, fontFamily: MONO, fontSize: 24 * k, color: B.ink2 }}>{title}</span>
      </div>
      <div style={{ padding: `${26 * k}px ${34 * k}px`, width: w - 68 * k }}>
        {shown.map((l, i) => {
          const chars = Math.floor((f - l.at * FPS) * 2.2); // 每帧约 2 个字，像真人看着它刷出来
          const txt = l.text.slice(0, Math.max(0, chars));
          const typing = chars < l.text.length;
          return (
            <div key={i} style={{ fontFamily: MONO, fontSize: 34 * k, lineHeight: 1.6, color: TONE[l.tone ?? 'plain'], whiteSpace: 'pre-wrap', wordBreak: 'break-all', marginBottom: 6 * k }}>
              {l.tone === 'cmd' ? '$ ' : ''}{txt}
              {i === last && (typing || Math.floor(f / 15) % 2 === 0) && <span style={{ display: 'inline-block', width: 14 * k, height: 30 * k, marginLeft: 4 * k, verticalAlign: 'middle', background: B.gold }} />}
            </div>
          );
        })}
      </div>
    </div>
  );
};

// ── 步骤/清单：逐行点亮 ────────────────────────────────────────
const MARK = { ok: ['✓', '#7ee2a8'], fail: ['✗', '#ff7b72'], warn: ['!', '#ffc56b'] } as const;
const Steps: React.FC<{ title?: string; items: StepItem[]; compact?: boolean }> = ({ title, items, compact }) => {
  const p = useP();
  const { k } = useShell();
  // 行少（≤3）时放大，面板不空出一大块
  const big = !compact && items.length <= 3;
  const rowH = (compact ? 74 : big ? 150 : 104) * k;
  const fs = compact ? 32 : big ? 50 : 40, ns = big ? 30 : 26, cs = compact ? 46 : big ? 72 : 60;
  const f = useCurrentFrame();
  const lit = items.filter((it) => f >= it.at * FPS).length - 1; // 最新点亮的那行
  return (
    <div style={{ position: 'absolute', inset: 0, padding: `${(title ? 30 : 46) * k}px ${46 * k}px` }}>
      {title && <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: 28 * k, color: B.ink2, letterSpacing: 2 * k, marginBottom: 18 * k }}>{title}</div>}
      {items.map((it, i) => {
        const a = p(it.at, 0.45);
        const m = it.state ? MARK[it.state] : null;
        return (
          <div key={i} style={{ position: 'relative', height: rowH, display: 'flex', alignItems: 'center', gap: 26 * k, borderBottom: `1px solid ${B.line}`, opacity: 0.5 + 0.5 * a }}>
            <div style={{ position: 'absolute', left: -46 * k, top: 0, bottom: 0, width: 6 * k, background: B.gold, scale: `1 ${a}`, transformOrigin: 'top' }} />
            {i === lit && <LiveSweep from={it.at * FPS} />}
            <div style={{ width: cs * k, height: cs * k, borderRadius: 99, flex: 'none', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: NUM, fontWeight: 700, fontSize: cs * 0.5 * k, color: a > 0.5 ? B.bg : B.ink3, background: a > 0.5 ? B.gold : 'transparent', border: `2px solid ${a > 0.5 ? B.gold : B.ink3}` }}>{i + 1}</div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: fs * k, color: B.ink, whiteSpace: 'nowrap', translate: `${(1 - a) * 24 * k}px 0px` }}>{it.text}</div>
              {it.note && <div style={{ fontFamily: SANS, fontSize: ns * k, color: B.ink2, marginTop: 6 * k, whiteSpace: 'nowrap' }}>{it.note}</div>}
            </div>
            {m && <div style={{ fontFamily: SANS, fontWeight: 900, fontSize: (compact ? 38 : big ? 60 : 46) * k, color: m[1], scale: String(interpolate(a, [0.5, 0.8, 1], [0, 1.4, 1], clamp)) }}>{m[0]}</div>}
          </div>
        );
      })}
    </div>
  );
};

/** 当前这行上每 2 秒扫过一道淡金光：静着的时候内容也在动（不晃镜头） */
export const LiveSweep: React.FC<{ from: number }> = ({ from }) => {
  const f = useCurrentFrame();
  const t = f - from - 10;
  if (t < 0) return null;
  const x = ((t % 60) / 60) * 160 - 30;
  return <div style={{ position: 'absolute', left: '-6%', right: 0, top: 0, bottom: 0, pointerEvents: 'none', background: `linear-gradient(100deg, transparent ${x - 14}%, rgba(233,201,139,.16) ${x}%, transparent ${x + 14}%)` }} />;
};

// ── 大数字：数上去，右边一列校验项 ──────────────────────────────
const Stat: React.FC<{ b: Extract<Block, { kind: 'stat' }>; w: number; h: number }> = ({ b, w, h }) => {
  const p = useP();
  const { k } = useShell();
  const c = p(b.at, 1.2, Easing.out(Easing.cubic));
  const v = (b.value * c).toFixed(b.decimals ?? 0);
  const left = b.checks ? w * 0.48 : w;
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <div style={{ position: 'absolute', left: 0, top: 0, width: left, height: h, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 10 * k }}>
          <span style={{ fontFamily: NUM, fontWeight: 700, fontSize: 220 * k, lineHeight: 1, color: B.gold, textShadow: '0 0 40px rgba(233,201,139,.35)' }}>{v}</span>
          <span style={{ fontFamily: SERIF, fontWeight: 700, fontSize: 70 * k, color: B.ink }}>{b.unit}</span>
        </div>
        <div style={{ marginTop: 22 * k, fontFamily: SANS, fontWeight: 700, fontSize: 32 * k, color: B.ink2 }}>{b.label}</div>
        <div style={{ marginTop: 26 * k, width: 360 * k, height: 4 * k, background: B.line }}>
          <div style={{ width: `${c * 100}%`, height: '100%', background: B.gold }} />
        </div>
      </div>
      {b.checks && (
        <div style={{ position: 'absolute', left, top: 0, width: w - left, height: h, borderLeft: `1px solid ${B.line}` }}>
          <Steps items={b.checks} compact title="自动校验" />
        </div>
      )}
    </div>
  );
};

export const BlockView: React.FC<{ block: Block; asset: string; w: number; h: number }> = ({ block, asset, w, h }) => {
  switch (block.kind) {
    case 'shots':
      return <Shots items={block.items} asset={asset} w={w} h={h} />;
    case 'terminal':
      return <Terminal title={block.title} lines={block.lines} w={w} h={h} />;
    case 'steps':
      return <Steps title={block.title} items={block.items} />;
    case 'stat':
      return <Stat b={block} w={w} h={h} />;
  }
};
