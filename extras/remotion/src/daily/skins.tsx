// 布景：每套给 背景（Backdrop）、面板外框（Panel）、页间转场（move）。品牌壳（底色、配色、字体、角标、字幕、片尾）不在这里，用 brand.tsx。
// 每条视频换一套，相邻两条不重样（规矩第四节第 8 条：除品牌壳外背景、面板、转场每条都换）。
import React from 'react';
import { interpolate, useCurrentFrame } from 'remotion';
import { B, BrandBg, useShell } from '../brand/brand';
import type { SkinId } from './types';

const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
export const MONO = '"Cascadia Mono","Consolas","Noto Sans SC",monospace';

export type Skin = {
  Backdrop: React.FC;
  Panel: React.FC<{ x: number; y: number; w: number; h: number; label?: string; children?: React.ReactNode }>;
  /**
   * 页间转场：p 从 0 到 1。dir=-1 是离场（本页走），dir=1 是进场（下一页来）。
   * 返回给整页（面板 + 标签）用的样式，标题另有自己的进出（engine 里）。
   */
  move: (p: number, dir: 1 | -1, k: number) => React.CSSProperties;
};

// ── 第 1 套：金线网格 ───────────────────────────────────────────────
// 背景：极淡的金色细网格 + 四角对位标；面板：近黑面板、金色发丝边、四角金色折角；转场：横甩（带运动模糊的横向甩出甩入）。
const GridBackdrop: React.FC = () => {
  const f = useCurrentFrame();
  const { k, width, height } = useShell();
  const step = 80 * k;
  // 一道很淡的金光每 6 秒从左扫到右，让静止的网格也有呼吸（不平移背景）
  const sweep = ((f % 180) / 180) * 140 - 20;
  return (
    <>
      <BrandBg />
      <div style={{ position: 'absolute', inset: 0, opacity: 0.07, backgroundImage: `linear-gradient(${B.gold} 1px, transparent 1px), linear-gradient(90deg, ${B.gold} 1px, transparent 1px)`, backgroundSize: `${step}px ${step}px`, backgroundPosition: `${(width % step) / 2}px ${(height % step) / 2}px` }} />
      <div style={{ position: 'absolute', inset: 0, opacity: 0.05, background: `linear-gradient(100deg, transparent ${sweep - 12}%, ${B.gold} ${sweep}%, transparent ${sweep + 12}%)` }} />
      <div style={{ position: 'absolute', inset: 0, background: 'radial-gradient(ellipse 80% 75% at 50% 50%, transparent 55%, rgba(0,0,0,.7) 100%)' }} />
      {[[60 * k, 60 * k], [width - 60 * k, 60 * k], [60 * k, height - 60 * k], [width - 60 * k, height - 60 * k]].map(([x, y], i) => (
        <div key={i} style={{ position: 'absolute', left: x - 14 * k, top: y - 14 * k, width: 28 * k, height: 28 * k, opacity: 0.35 }}>
          <div style={{ position: 'absolute', left: 13 * k, top: 0, width: 2 * k, height: 28 * k, background: B.gold }} />
          <div style={{ position: 'absolute', left: 0, top: 13 * k, width: 28 * k, height: 2 * k, background: B.gold }} />
        </div>
      ))}
    </>
  );
};

const GridPanel: Skin['Panel'] = ({ x, y, w, h, label, children }) => {
  const { k } = useShell();
  const c = 26 * k; // 折角长度
  const corner = (s: React.CSSProperties) => <div style={{ position: 'absolute', width: c, height: c, borderColor: B.gold, borderStyle: 'solid', borderWidth: 0, ...s }} />;
  return (
    <div style={{ position: 'absolute', left: x, top: y, width: w, height: h }}>
      <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(180deg, #0f1013 0%, #08090b 100%)', border: `1px solid rgba(233,201,139,.28)`, boxShadow: '0 30px 80px rgba(0,0,0,.6)', overflow: 'hidden' }}>
        {children}
      </div>
      {corner({ left: -6 * k, top: -6 * k, borderLeftWidth: 3 * k, borderTopWidth: 3 * k })}
      {corner({ right: -6 * k, top: -6 * k, borderRightWidth: 3 * k, borderTopWidth: 3 * k })}
      {corner({ left: -6 * k, bottom: -6 * k, borderLeftWidth: 3 * k, borderBottomWidth: 3 * k })}
      {corner({ right: -6 * k, bottom: -6 * k, borderRightWidth: 3 * k, borderBottomWidth: 3 * k })}
      {label && (
        <div style={{ position: 'absolute', left: 0, top: -40 * k, fontFamily: MONO, fontSize: 24 * k, letterSpacing: 2 * k, color: B.gold, opacity: 0.85 }}>
          ▍{label}
        </div>
      )}
    </div>
  );
};

const gridMove: Skin['move'] = (p, dir, k) => {
  // 离场：向左甩出；进场：从右甩入。速度最快时加横向拉伸当运动模糊（不用淡出）
  const x = dir === -1 ? -p * p * 2300 * k : (1 - p) * (1 - p) * 2300 * k;
  const speed = dir === -1 ? p : 1 - p;
  return { translate: `${x}px 0px`, scale: `${1 + speed * 0.25} 1`, filter: speed > 0.05 ? `blur(${speed * 14 * k}px)` : undefined };
};

const gridline: Skin = { Backdrop: GridBackdrop, Panel: GridPanel, move: gridMove };

// 另外三套（胶片 / 玻璃 / 档案）第 3 段再做，先都指向金线网格，免得引用出错
export const SKINS: Record<SkinId, Skin> = { gridline, film: gridline, glass: gridline, archive: gridline };

export const ease = (f: number, a: number, b: number) => interpolate(f, [a, b], [0, 1], clamp);
