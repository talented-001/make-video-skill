// 逐字时间：画面动作“念到才出”（make-video 规矩第四节第 17 条，2026-12-05 从 director04/shared.tsx 抽出来的通用版）。
// words.json 由 make-video 的 scripts\做字幕.py 生成（一段一项：text 不含标点，t 是每个字的开始秒）。
// 用法：
//   import WORDS from './words.json';
//   import { makeWords } from '../lib/words';
//   export const { W, WE } = makeWords(WORDS, TIMINGS);   // TIMINGS: [{a, b}]，每段配音的起止秒
//   W(段, '词', 第几次出现)：念到这个词第一个字的秒数（段从 0 数，第几次从 0 数）。找不到会报错——改稿重配后靠它发现取词失效。
//   WE(段, '词')：念完这个词的秒数（下一个字开始；是最后一个词就取这段结束）。
export type WordSeg = { text: string; t: number[] };
const KEEP = (c: string) => !/[\s，。：；？！、“”"‘’（）,.:;?!()]/.test(c);

export const makeWords = (words: WordSeg[], timings: { a: number; b: number }[]) => {
  const find = (seg: number, word: string, nth: number) => {
    const w = words[seg];
    if (!w) throw new Error(`没有第 ${seg + 1} 段`);
    const key = [...word].filter(KEEP).join('');
    let i = -1;
    for (let n = 0; n <= nth; n++) {
      i = w.text.indexOf(key, i + 1);
      if (i < 0) throw new Error(`第 ${seg + 1} 段找不到“${word}”（第 ${nth + 1} 个）`);
    }
    return { w, key, idx: [...w.text.slice(0, i)].length };
  };
  const W = (seg: number, word: string, nth = 0) => {
    const { w, idx } = find(seg, word, nth);
    return w.t[idx];
  };
  const WE = (seg: number, word: string, nth = 0) => {
    const { w, key, idx } = find(seg, word, nth);
    const end = idx + [...key].length;
    return end < w.t.length ? w.t[end] : timings[seg].b;
  };
  return { W, WE };
};
