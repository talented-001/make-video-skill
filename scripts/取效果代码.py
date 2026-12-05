# -*- coding: utf-8 -*-
r"""把 Motion Prompt 效果的原版 Canvas 代码取出来，生成给 Remotion 用的 mpcells.ts（2026-12-05 加）。

讲到“效果库”时，画面里放真效果在跑，不画格子（规矩第四节第 16 条）。
用法：
  python 取效果代码.py <编号...> --out <video-samples\src\<代号>\mpcells.ts>
  例：python 取效果代码.py 001 085 109 229 --out video-samples\src\xxx\mpcells.ts
画面里：从 video-samples\src\director04\Real.tsx 复制 MPCanvas 组件（按时间画，u = 秒 mod 周期），
  <MPCanvas idx={0} t={秒} w={宽} />；画面小字写“Motion Prompt：showheyohtaki，MIT”。
编号去 motion-prompt skill 里查（search）。
"""
import argparse, json, sys
import os
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
# motion-prompt skill 的 data\v1 文件夹（github.com/showheyohtaki/motion-prompt）
if not os.environ.get('MOTION_PROMPT_BASE'):
    sys.exit('先设环境变量 MOTION_PROMPT_BASE = motion-prompt skill 里 data\v1 文件夹的完整路径')
DATA = Path(os.environ['MOTION_PROMPT_BASE'])
ap = argparse.ArgumentParser()
ap.add_argument('ids', nargs='+')
ap.add_argument('--out', required=True)
a = ap.parse_args()

cat = json.loads((DATA / 'catalog.json').read_text(encoding='utf-8'))
els = {e['id']: e for e in cat['elements']}
rows = []
for i in a.ids:
    i = i.zfill(3)
    if i not in els:
        sys.exit(f'没有这个编号：{i}')
    e = els[i]
    kit = (DATA / 'kit' / f"{e['pack']}.js").read_text(encoding='utf-8')
    el = (DATA / 'en' / 'e' / f'{i}.txt').read_text(encoding='utf-8')
    code = kit.rstrip('\n') + '\n\n' + el.rstrip('\n') + '\n\nreturn CELLS.find(Boolean);'
    name = e['name'].get('zh-Hans') or e['name']['en']
    rows.append(f"  {{ id: '{i}', name: {json.dumps(name, ensure_ascii=False)}, w: {int(e['width'])}, h: {int(e['height'])}, "
                f"cycle: {float(e['cycle'])}, code: {json.dumps(code)} }},")
    print(i, name, e['width'], 'x', e['height'], '周期', e['cycle'], '秒')
out = Path(a.out)
out.write_text('// Motion Prompt 效果的原版 Canvas 代码（MIT，(c) 2026 Shohei Ohtaki，showheyohtaki/motion-prompt），'
               '由 make-video 的 取效果代码.py 从本机 skill 数据生成，勿手改\n'
               'export type MP = { id: string; name: string; w: number; h: number; cycle: number; code: string };\n'
               'export const MPS: MP[] = [\n' + '\n'.join(rows) + '\n];\n', encoding='utf-8')
print('写好：', out)
