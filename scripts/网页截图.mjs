// 用 Remotion 自带的无界面浏览器打开一个网址，等一会儿，截一张图（第 2 集截 Remotion Studio 真实画面用）
// 用法：node 网页截图.mjs <网址> <输出图片.png> [宽=1600] [高=1000] [等待毫秒=6000]
import { spawn } from 'node:child_process';
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

// 浏览器：Remotion 项目 node_modules/.remotion/chrome-headless-shell/ 下的 chrome-headless-shell.exe，或任意 Chrome；用环境变量 CHROME_PATH 指定
const chrome = process.env.CHROME_PATH;
if (!chrome) { console.error('先设环境变量 CHROME_PATH = 无界面浏览器的完整路径'); process.exit(1); }
const [url, out, w = '1600', h = '1000', wait = '6000'] = process.argv.slice(2);
const width = Number(w), height = Number(h);
const port = 9338;
const proc = spawn(chrome, [`--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), 'hs-'))}`, `--window-size=${width},${height}`, 'about:blank']);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let targets;
for (let i = 0; i < 40; i++) {
  try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await sleep(250); }
}
const ws = new WebSocket(targets.find((t) => t.type === 'page').webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0; const pending = {};
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (pending[m.id]) { pending[m.id](m.result); delete pending[m.id]; } };
const send = (method, params = {}) => new Promise((r) => { pending[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url });
await sleep(Number(wait));
const shot = await send('Page.captureScreenshot', { format: 'png' });
writeFileSync(out, Buffer.from(shot.data, 'base64'));
console.log('已截图：', out);
ws.close(); proc.kill();
