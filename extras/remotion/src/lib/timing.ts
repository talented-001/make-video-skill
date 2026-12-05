// 时间工具（日更模板和手写作品共用，2026-12-04 从 daily/ 挪来）：数据文件里的时间都写成“第几段的百分之几处”，配音一换，动作自动跟着走。
// timings 来自 dub.py 全文 生成的 timings.json（每段配音的起止秒数）；配音前用字数估算一份占位。
import type { Sub } from '../daily/types';

export type SegTime = { a: number; b: number };

/** seg(i, f)：第 i 段（从 0 数）开始后 f 比例处的秒数；f 可以 >1 或 <0 */
export const makeSeg = (t: SegTime[], offset = 0) => (i: number, f = 0) => offset + t[i].a + (t[i].b - t[i].a) * f;

/** 没配音时按字数估：每秒 5 个字，段间停 0.3 秒 */
export const estimate = (lines: string[], cps = 5, gap = 0.3): SegTime[] => {
  let t = 0;
  return lines.map((l) => {
    const d = [...l.replace(/\s/g, '')].length / cps;
    const s = { a: t, b: t + d };
    t += d + gap;
    return s;
  });
};

/**
 * 字幕：每段按标点切成小句，按字数分配时间（配音后换成 srt 的真实时间更准）。
 * 每条不超过约 13 个字（规矩第四节第 14 条），太长的在逗号处再切。
 */
export const subsByChars = (lines: string[], t: SegTime[], offset = 0): Sub[] => {
  const out: Sub[] = [];
  lines.forEach((l, i) => {
    const parts = l.split(/(?<=[，。：；？！])/).map((p) => p.trim()).filter(Boolean);
    const total = parts.reduce((n, p) => n + [...p].length, 0);
    let acc = 0;
    for (const p of parts) {
      const n = [...p].length;
      const a = t[i].a + ((t[i].b - t[i].a) * acc) / total;
      acc += n;
      const b = t[i].a + ((t[i].b - t[i].a) * acc) / total;
      out.push({ a: offset + a, b: offset + b, text: p.replace(/[，。：；]$/, '') });
    }
  });
  return out;
};
