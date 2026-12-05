// 一次打包，截多帧，拼成一张总览图，用来检查画面。
// 用法：node scripts/截帧检查.mjs <作品名> <帧号,帧号,...> <输出文件夹> [缩放=0.3]
import { bundle } from '@remotion/bundler';
import { renderStill, selectComposition } from '@remotion/renderer';
import path from 'node:path';
import fs from 'node:fs';

const [id, framesArg, outDir, scaleArg] = process.argv.slice(2);
const scale = Number(scaleArg || 0.3);
const frames = framesArg.split(',').map(Number);
fs.mkdirSync(outDir, { recursive: true });
const serveUrl = await bundle({ entryPoint: path.resolve('src/index.ts') });
const composition = await selectComposition({ serveUrl, id, inputProps: {} });
for (const frame of frames) {
  const output = path.join(outDir, `${id}-${String(frame).padStart(4, '0')}.png`);
  await renderStill({ serveUrl, composition, frame, output, scale, inputProps: {} });
  console.log('ok', frame);
}
