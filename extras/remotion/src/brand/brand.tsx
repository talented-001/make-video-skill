// 账号的品牌壳（作者选的是 A「暗场金线」）。把下面的 NAME 换成你自己的账号名。
// 每条视频都一样的五样：角标、字幕样式、配色、片尾卡、封面模板。场景每条换新，这里的东西改之前先问用户。
// 不做片头标志动画：开头 3 秒要直接上成品（规矩.md 第二节），品牌靠全片角标认出来。
import React from 'react';
import { Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';

export const NAME = '你的账号名';

// ── 配色：近黑底 + 暖白字 + 香槟金（来自《6 个 skill 怎么选》的暗场影院）
export const B = {
  bg: '#040507', // 底
  bg2: '#0b0c0f', // 稍亮一层（卡片、面板）
  ink: '#f4efe6', // 主文字
  ink2: '#9c978d', // 次要文字
  ink3: '#5d5a54', // 更弱
  gold: '#e9c98b', // 强调色：关键字、细线、角标
  line: 'rgba(244,239,230,.16)', // 细线
  heart: '#ff5a6e', // 只给点赞爱心用
};
export const SANS = '"Noto Sans SC","Microsoft YaHei",sans-serif';
export const SERIF = '"Noto Serif SC","Source Han Serif SC","SimSun",serif';
export const NUM = '"Bahnschrift","Noto Sans SC",sans-serif';

const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
const OUT = Easing.bezier(0.16, 1, 0.3, 1);

/** 横屏还是竖屏，尺寸都按这个缩放（以 1920 宽横屏 / 1080 宽竖屏为基准） */
export const useShell = () => {
  const { width, height } = useVideoConfig();
  const v = height > width;
  return { v, k: v ? width / 1080 : width / 1920, width, height };
};

/** 底色：近黑 + 中间一点点暖光，所有场景铺在它上面 */
export const BrandBg: React.FC = () => (
  <div style={{ position: 'absolute', inset: 0, background: `radial-gradient(ellipse 70% 60% at 50% 45%, #121214 0%, ${B.bg} 70%)` }} />
);

/** 角标：右上角一道金线 + 宋体账号名。全片挂着，开头 0.4 秒淡入，不抢成品 */
export const Bug: React.FC<{ from?: number; dim?: number }> = ({ from = 0, dim = 0 }) => {
  const f = useCurrentFrame();
  const { v, k } = useShell();
  const a = interpolate(f, [from + 6, from + 18], [0, 1], clamp) * (1 - dim);
  return (
    <div style={{ position: 'absolute', top: (v ? 150 : 54) * k, right: (v ? 64 : 72) * k, display: 'flex', alignItems: 'center', gap: 14 * k, opacity: a * 0.92 }}>
      <div style={{ width: interpolate(f, [from + 6, from + 24], [0, 44 * k], { ...clamp, easing: OUT }), height: Math.max(1, 1.5 * k), background: B.gold }} />
      <span style={{ fontFamily: SERIF, fontWeight: 600, fontSize: 30 * k, letterSpacing: 6 * k, color: B.gold, textShadow: '0 0 12px rgba(0,0,0,.8)' }}>{NAME}</span>
    </div>
  );
};

/** 字幕：白字、无底板、黑色柔影；横屏贴底，竖屏放在抖音标题区上面 */
export const Subtitle: React.FC<{ text: string | null }> = ({ text }) => {
  const { v, k } = useShell();
  if (!text) return null;
  return (
    <div style={{ position: 'absolute', left: 0, right: 0, bottom: (v ? 520 : 64) * k, textAlign: 'center', padding: `0 ${80 * k}px` }}>
      <span style={{ fontFamily: SANS, fontWeight: 600, fontSize: (v ? 58 : 50) * k, lineHeight: 1.35, letterSpacing: 2 * k, color: '#fff', textShadow: '0 0 10px rgba(0,0,0,.9), 0 2px 4px #000' }}>
        {text.replace(/[，。：；]$/, '')}
      </span>
    </div>
  );
};

/** 关键字金色：在字幕、标题里把 [[ ]] 包住的部分染成金色 */
export const Gold: React.FC<{ s: string }> = ({ s }) => (
  <>{s.split(/(\[\[.+?\]\])/).map((p, i) => (p.startsWith('[[') ? <span key={i} style={{ color: B.gold }}>{p.slice(2, -2)}</span> : <React.Fragment key={i}>{p}</React.Fragment>))}</>
);

/**
 * 片尾卡（固定版式，每条只换文字）：
 * 0～ 评论问题（宋体大字，关键字金色）→ 评论框打出关键词、发送 → 关注按钮被点 → 爱心炸开 → 账号名落款。
 * 时长约 5 秒（150 帧），from 是它在整片里的起始帧。
 */
export const EndCard: React.FC<{ from: number; question: string; reply: string; replyHint?: string }> = ({ from, question, reply, replyHint = '评论区回复' }) => {
  const f = useCurrentFrame() - from;
  const { v, k } = useShell();
  if (f < 0) return null;
  const s = (a: number, b: number, e = OUT) => interpolate(f, [a, b], [0, 1], { ...clamp, easing: e });
  const qIn = 0.35 + 0.65 * s(0, 14); // 一进场就有亮度，接上一场时不黑
  const box = s(18, 32);
  const typed = Math.floor(interpolate(f, [34, 34 + reply.length * 4], [0, reply.length], clamp));
  const sent = s(34 + reply.length * 4 + 6, 34 + reply.length * 4 + 14);
  const t2 = 34 + reply.length * 4 + 20; // 关注
  const follow = s(t2, t2 + 8);
  const like = s(t2 + 14, t2 + 22);
  const sign = s(t2 + 30, t2 + 46);
  const W = v ? 900 : 1180;
  const sweep = (((f - (t2 + 46)) % 60) + 60) % 60 / 60; // 落款上的金光，每 2 秒扫一次
  const beat = f > t2 + 22 ? 1 + Math.max(0, Math.sin((f - t2 - 22) / 9)) * 0.08 : 1; // 爱心轻跳，最后几秒也在动
  return (
    <div style={{ position: 'absolute', inset: 0 }}>
      <BrandBg />
      {/* 金色微尘缓缓上飘：片尾最后几秒画面也一直在动 */}
      {Array.from({ length: 36 }).map((_, i) => {
        const x = (i * 197) % 100, sp = 0.35 + ((i * 53) % 10) / 14, y = 105 - (((f * sp + i * 37) % 130));
        return <div key={i} style={{ position: 'absolute', left: `${x}%`, top: `${y}%`, width: (4 + (i % 5)) * k, height: (4 + (i % 5)) * k, borderRadius: 99, background: B.gold, opacity: 0.25 + (i % 3) * 0.15 }} />;
      })}
      <div style={{ position: 'absolute', inset: 0, scale: String(interpolate(f, [0, 150], [1, 1.12], clamp)) }}>
      <div style={{ position: 'absolute', left: 0, right: 0, top: (v ? 600 : 200) * k, textAlign: 'center', opacity: qIn, translate: `0px ${(1 - qIn) * 24 * k}px` }}>
        <div style={{ fontFamily: SERIF, fontWeight: 700, fontSize: (v ? 84 : 96) * k, lineHeight: 1.3, letterSpacing: 4 * k, color: B.ink, padding: `0 ${80 * k}px` }}><Gold s={question} /></div>
      </div>
      {/* 评论框 */}
      <div style={{ position: 'absolute', left: '50%', top: (v ? 960 : 470) * k, width: W * k, translate: `-50% ${(1 - box) * 30 * k}px`, opacity: box, display: 'flex', alignItems: 'center', gap: 20 * k, padding: `${22 * k}px ${30 * k}px`, borderRadius: 999, border: `1px solid ${B.line}`, background: 'rgba(244,239,230,.05)' }}>
        <span style={{ fontFamily: SANS, fontSize: 36 * k, color: B.ink2, whiteSpace: 'nowrap' }}>{replyHint}</span>
        <span style={{ flex: 1, fontFamily: SANS, fontWeight: 700, fontSize: 44 * k, color: B.gold, letterSpacing: 2 * k }}>
          {reply.slice(0, typed)}
          <span style={{ opacity: typed < reply.length && Math.floor(f / 8) % 2 === 0 ? 1 : 0, color: B.ink }}>|</span>
        </span>
        <span style={{ fontFamily: SANS, fontWeight: 700, fontSize: 32 * k, padding: `${10 * k}px ${28 * k}px`, borderRadius: 999, color: sent > 0.5 ? B.bg : B.ink2, background: sent > 0.5 ? B.gold : 'transparent', border: `1px solid ${sent > 0.5 ? B.gold : B.line}`, scale: String(1 + Math.sin(Math.min(sent, 1) * Math.PI) * 0.12) }}>{sent > 0.5 ? '已发送' : '发送'}</span>
      </div>
      {/* 关注 + 点赞 */}
      <div style={{ position: 'absolute', left: 0, right: 0, top: (v ? 1150 : 640) * k, display: 'flex', justifyContent: 'center', gap: 60 * k, opacity: s(t2 - 8, t2) }}>
        <div style={{ fontFamily: SANS, fontWeight: 700, fontSize: 40 * k, padding: `${16 * k}px ${44 * k}px`, borderRadius: 999, color: follow > 0.5 ? B.ink2 : B.bg, background: follow > 0.5 ? 'transparent' : B.gold, border: `1px solid ${B.gold}`, scale: String(1 + Math.sin(follow * Math.PI) * 0.1) }}>{follow > 0.5 ? '✓ 已关注' : '＋ 关注'}</div>
        <div style={{ position: 'relative', width: 90 * k, height: 90 * k, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <div style={{ scale: String(beat) }}><Heart size={72 * k} on={like} /></div>
          {Array.from({ length: 10 }).map((_, i) => {
            const ang = (i / 10) * Math.PI * 2;
            const r = like * 90 * k;
            return <div key={i} style={{ position: 'absolute', width: 10 * k, height: 10 * k, borderRadius: 99, background: i % 2 ? B.heart : B.gold, translate: `${Math.cos(ang) * r}px ${Math.sin(ang) * r}px`, opacity: like > 0 && like < 1 ? 1 - like : 0 }} />;
          })}
        </div>
      </div>
      {/* 落款 */}
      <div style={{ position: 'absolute', left: 0, right: 0, top: (v ? 1400 : 840) * k, display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 22 * k, opacity: sign }}>
        <div style={{ width: sign * 80 * k, height: 1.5 * k, background: B.gold }} />
        <span style={{ fontFamily: SERIF, fontWeight: 600, fontSize: 44 * k, letterSpacing: 12 * k, color: 'transparent', backgroundImage: `linear-gradient(100deg, ${B.gold} ${sweep * 140 - 30}%, #fff6e0 ${sweep * 140 - 15}%, ${B.gold} ${sweep * 140}%)`, WebkitBackgroundClip: 'text', backgroundClip: 'text' }}>{NAME}</span>
        <div style={{ width: sign * 80 * k, height: 1.5 * k, background: B.gold }} />
      </div>
      </div>
    </div>
  );
};

/** 估算一行字有多宽（以字号为 1）：中文算 1.03，英文、数字、空格算 0.56，金色标记不算 */
const longest = (t: string) => Math.max(...t.split('\n').map((l) => [...l.replace(/\[\[|\]\]/g, '')].reduce((w, c) => w + (c.charCodeAt(0) < 0x2e80 ? 0.56 : 1.03), 0)));

const Heart: React.FC<{ size: number; on: number }> = ({ size, on }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" style={{ scale: String(1 + Math.sin(on * Math.PI) * 0.35) }}>
    <path d="M12 21s-7.5-4.6-10-9.3C.4 8.4 2.4 4.5 6 4.5c2.1 0 3.4 1.2 4 2.2.6-1 1.9-2.2 4-2.2 3.6 0 5.6 3.9 4 7.2C19.5 16.4 12 21 12 21z" fill={on > 0.5 ? B.heart : 'none'} stroke={on > 0.5 ? B.heart : B.ink2} strokeWidth={1.6} />
  </svg>
);

/**
 * 封面模板：上面一块放这条视频自己的彩色代表图（children），下面是大字。
 * title 里用 [[ ]] 标金色关键字；竖版文字区占画面 40% 以上（规矩：至少三分之一）。
 */
export const CoverShell: React.FC<{ title: string; sub?: string; children?: React.ReactNode }> = ({ title, sub, children }) => {
  const { width, height } = useVideoConfig();
  const v = height > width;
  const k = width / (v ? 1200 : 1440);
  const imgH = v ? height * 0.52 : height * 0.5;
  return (
    <div style={{ position: 'absolute', inset: 0, background: B.bg, overflow: 'hidden' }}>
      <div style={{ position: 'absolute', left: 0, right: 0, top: 0, height: imgH, overflow: 'hidden' }}>
        {children}
        <div style={{ position: 'absolute', inset: 0, background: `linear-gradient(to bottom, transparent 78%, ${B.bg} 100%)` }} />
      </div>
      <div style={{ position: 'absolute', top: 40 * k, right: 48 * k, display: 'flex', alignItems: 'center', gap: 12 * k }}>
        <div style={{ width: 40 * k, height: 2 * k, background: B.gold }} />
        <span style={{ fontFamily: SERIF, fontWeight: 600, fontSize: 32 * k, letterSpacing: 6 * k, color: B.gold, textShadow: '0 0 10px #000' }}>{NAME}</span>
      </div>
      <div style={{ position: 'absolute', left: 60 * k, right: 60 * k, top: imgH - 20 * k, bottom: 50 * k, display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', textAlign: 'center' }}>
        <div style={{ fontFamily: SERIF, fontWeight: 900, fontSize: Math.min((v ? 170 : 128) * k, (width - 140 * k) / longest(title)), lineHeight: 1.18, letterSpacing: 4 * k, color: B.ink, whiteSpace: 'nowrap' }}>
          {title.split('\n').map((l, i) => <div key={i}><Gold s={l} /></div>)}
        </div>
        {sub && <div style={{ marginTop: 26 * k, fontFamily: SANS, fontWeight: 700, fontSize: (v ? 72 : 56) * k, color: B.gold, letterSpacing: 4 * k }}>{sub}</div>}
      </div>
    </div>
  );
};
