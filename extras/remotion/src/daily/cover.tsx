// 日更快模板的封面：品牌壳 CoverShell（上半彩色代表图、下半宋体大字），上半放这条的几张截图错落叠放。
// 尺寸按规矩第七节：横 4:3（1440×1080）、竖 3:4（1080×1440）。
import React from 'react';
import { Img, staticFile, useVideoConfig } from 'remotion';
import { CoverShell } from '../brand/brand';

export type CoverProps = { title: string; /** 竖版用的标题（可以拆行放大），不写就用 title */ titleV?: string; sub?: string; asset: string; images: string[] };

export const DailyCover: React.FC<CoverProps> = ({ title, titleV, sub, asset, images }) => {
  const n = images.length;
  const { width, height } = useVideoConfig();
  return (
    <CoverShell title={height > width && titleV ? titleV : title} sub={sub}>
      <div style={{ position: 'absolute', inset: 0, background: 'radial-gradient(ellipse 70% 80% at 50% 60%, #2a2216 0%, #040507 75%)' }} />
      <div style={{ position: 'absolute', inset: 0, containerType: 'size' }}>
        {images.map((src, i) => {
          const mid = (n - 1) / 2, d = i - mid;
          return (
            <div key={src} style={{ position: 'absolute', left: '50%', top: '54%', width: 'min(62cqh, 38cqw)', aspectRatio: '4 / 3', translate: `calc(-50% + ${d} * min(46cqh, 24cqw)) calc(-50% + ${Math.abs(d) * 6}cqh)`, rotate: `${d * 6}deg`, zIndex: 10 - Math.abs(d), borderRadius: '1.5cqh', overflow: 'hidden', boxShadow: '0 3cqh 8cqh rgba(0,0,0,.7), 0 0 0 0.4cqh rgba(233,201,139,.55)' }}>
              <Img src={staticFile(`daily/${asset}/${src}`)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
            </div>
          );
        })}
      </div>
    </CoverShell>
  );
};

export const openmotionCover: CoverProps = {
  title: '[[OpenMotion]] 复刻视频',
  titleV: '[[OpenMotion]]\n复刻一条视频',
  sub: '还会自己挑毛病',
  asset: 'openmotion',
  images: ['mine-12.jpg', 'mine-4.jpg', 'mine-24.jpg'],
};
