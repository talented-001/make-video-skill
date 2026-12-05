# -*- coding: utf-8 -*-
"""用户音色配音（VoiceStudio + VoxCPM2）。

两种用法：
  全文：python dub.py 全文 念稿.txt 输出文件夹 [--only 3,5] [--seed 11]
        念稿.txt 每行一段。输出 seg_01.wav…、full.wav、full.mp3、timings.json（每段起止秒数）。
        --only 只重配某几段，其余沿用已有的 seg 文件再重新拼。
  候选：python dub.py 候选 念稿.txt 输出文件夹 --lines 3,5 [--seeds 11,23,37]
        给指定段落各出几个版本，转 mp3，并拼一个"嘀一声换下一个"的 连着听.mp3，顺序写在 清单.txt。

VoiceStudio 没开、又设了 VOICESTUDIO_EXE 时会自动启动它，最多等 3 分钟。
需要先装好 VoiceStudio（github.com/debpalash/VoiceStudio）并在里面下载 VoxCPM2 模型。
环境变量：VOICESTUDIO_API（默认 http://127.0.0.1:3900）、VOICESTUDIO_EXE（VoiceStudio.exe 完整路径，设了才会自动启动）、
VOICESTUDIO_PROXY（可选，例如 http://127.0.0.1:端口号，VoiceStudio 下载模型要走代理时用）。
"""
import argparse, json, re, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOICE = HERE.parent / 'assets' / 'voice'
import os
FF = os.environ.get('FFMPEG', 'ffmpeg')    # ffmpeg 不在 PATH 里就设环境变量 FFMPEG=完整路径
FP = os.environ.get('FFPROBE', 'ffprobe')  # 同上，FFPROBE
API = os.environ.get('VOICESTUDIO_API', 'http://127.0.0.1:3900')
# 第 1 集定稿：减鼻音、把超过 0.45 秒的停顿压到 0.35 秒、去头尾静音、统一响度
POST = ('silenceremove=stop_periods=-1:stop_duration=0.45:stop_threshold=-42dB:stop_silence=0.35,'
        'silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.15,areverse,'
        'silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse,'
        'highpass=f=80,equalizer=f=450:t=q:w=1.2:g=-2,equalizer=f=1000:t=q:w=1.2:g=-3,'
        'equalizer=f=3500:t=q:w=1.0:g=2,loudnorm=I=-16:TP=-1.5:LRA=8')


def ff(*args):
    subprocess.run([FF, '-hide_banner', '-y', '-loglevel', 'error', *args], check=True)


def duration(p):
    out = subprocess.run([FP, '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def healthy():
    try:
        return urllib.request.urlopen(API + '/health', timeout=3).status == 200
    except Exception:
        return False


def warn_gpu_busy():
    """显卡被别的程序占着时，VoxCPM2 一句话会从几秒拖到几分钟（2026-11-21 实测 96% 占用时一句要 1～6 分钟）。"""
    try:
        u = int(subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu', '--format=csv,noheader,nounits'],
                               capture_output=True, text=True, timeout=10).stdout.split()[0])
    except Exception:
        return
    if u > 40:
        print(f'⚠ 显卡现在已经被占用 {u}%，配音会很慢。先关掉动态壁纸（Wallpaper Engine）、游戏、正在渲染的视频再配。', flush=True)


def ensure_server():
    warn_gpu_busy()
    if healthy():
        return
    exe = os.environ.get('VOICESTUDIO_EXE')
    if not exe:
        sys.exit('VoiceStudio 没开。先手动打开它（或设环境变量 VOICESTUDIO_EXE=VoiceStudio.exe 的完整路径，让脚本自动启动）。')
    print('VoiceStudio 没开，正在启动…', flush=True)
    env = dict(os.environ)
    proxy = os.environ.get('VOICESTUDIO_PROXY')
    if proxy:
        env.update(HTTP_PROXY=proxy, HTTPS_PROXY=proxy, NO_PROXY='localhost,127.0.0.1')
    # 注：在应用商店版 Claude 桌面端里，这样启动的程序会被放进 Claude 的沙盒；
    # 想让它在沙盒外运行，可以改用 PowerShell 的 Invoke-CimMethod Win32_Process Create。
    subprocess.Popen([exe], env=env, creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))
    for _ in range(90):
        time.sleep(2)
        if healthy():
            print('VoiceStudio 已就绪', flush=True)
            return
    sys.exit('VoiceStudio 3 分钟内没启动好。手动打开它看看有没有报错（下载模型要联网，可能要设 VOICESTUDIO_PROXY）。')


COMMA = False  # 英文前后加逗号。2026-11-21 起默认不加：加了每个英文词前后都停一下，用户听着卡壳（--英文加逗号 打开）
TEMPO = 1.0    # 语速倍数（后期变速，不变调）
PAUSE = 0.35   # 句中停顿最长留多少秒
LANG = 'chinese'  # 传给模型的语言；中英混读用 auto（不传，让模型自己判断）
SPEED = 1.0    # 模型原生语速（比后期变速自然）


def fix_text(t, allow_digits=False):
    """中英文之间留一个空格（默认）或加逗号（旧做法）；有阿拉伯数字就报错（要先写成汉字，读法才可控）。"""
    t = t.strip()
    sep = '，' if COMMA else ' '
    t = re.sub(r'(?<=[\u4e00-\u9fff])\s*([A-Za-z][A-Za-z0-9 .\-+]*[A-Za-z0-9]|[A-Za-z])', sep + r'\1', t)
    t = re.sub(r'([A-Za-z0-9])\s*(?=[\u4e00-\u9fff])', r'\1' + sep, t)
    if not allow_digits and re.search(r'\d', re.sub(r'[A-Za-z]+\d+[A-Za-z0-9]*', '', t)):
        sys.exit(f'这句里有阿拉伯数字，请先写成汉字（例如"两百八十亿"），确实要保留就加 --allow-digits：\n{t}')
    return t


def generate(text, seed, out_wav, cfg='1.8', steps=25):
    raw = out_wav.with_name('raw_' + out_wav.name)
    ref_text = (VOICE / '参考录音文字.txt').read_text('utf-8').strip()
    # 2026-11-21 用户选定 C 版：不加音色描述，只照参考录音模仿（和本人音色相似度 0.88，加旧描述只有 0.79）。
    # 想再加描述，就在 assets\voice\ 放一个非空的 音色描述.txt；旧描述存为 音色描述-旧版不用.txt。
    desc = VOICE / '音色描述.txt'
    instruct = desc.read_text('utf-8').strip() if desc.exists() else ''
    t0 = time.time()
    cmd = [
        'curl.exe', '-s', '-w', '%{http_code}', '-o', str(raw), '-X', 'POST', API + '/generate',
        '--form-string', 'engine=voxcpm2', *(['--form-string', f'language={LANG}'] if LANG else []), '--form-string', f'speed={SPEED}',
        '--form-string', f'text={text}',
        '-F', f'ref_audio=@{VOICE / "参考录音.wav"};type=audio/wav',
        '--form-string', f'ref_text={ref_text}',
        '--form-string', f'num_step={steps}', '--form-string', f'guidance_scale={cfg}',
        '--form-string', f'seed={seed}', '--max-time', '900']
    if instruct:
        cmd += ['--form-string', f'instruct={instruct}']
    code = subprocess.run(cmd, capture_output=True, text=True).stdout
    if code != '200':
        print(f'  失败 http={code}：{text[:20]}…', flush=True)
        return False
    post = POST.replace('stop_duration=0.45', f'stop_duration={PAUSE + 0.1:.2f}').replace('stop_silence=0.35', f'stop_silence={PAUSE:.2f}')
    if TEMPO != 1.0:
        post = post.replace('highpass=f=80', f'atempo={TEMPO},highpass=f=80')
    ff('-i', str(raw), '-af', post, '-ar', '24000', '-ac', '1', str(out_wav))
    raw.unlink(missing_ok=True)
    print(f'  {out_wav.name} 好了（{time.time() - t0:.0f} 秒）', flush=True)
    return True


def to_mp3(wav, mp3):
    ff('-i', str(wav), '-codec:a', 'libmp3lame', '-q:a', '3', str(mp3))


def concat(files, out):
    lst = out.with_suffix('.list.txt')
    lst.write_text(''.join(f"file '{Path(f).as_posix()}'\n" for f in files), 'utf-8')
    ff('-f', 'concat', '-safe', '0', '-i', str(lst), '-ar', '24000', '-ac', '1', str(out))
    lst.unlink()


def read_lines(p):
    return [l.strip() for l in Path(p).read_text('utf-8-sig').splitlines() if l.strip()]


def cmd_full(a):
    paras = read_lines(a.text)
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    only = {int(x) for x in a.only.split(',')} if a.only else None
    ensure_server()
    for i, p in enumerate(paras, 1):
        seg = out / f'seg_{i:02d}.wav'
        if only and i not in only and seg.exists():
            continue
        generate(fix_text(p, a.allow_digits), a.seed, seg)
    gap = out / 'gap.wav'
    ff('-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono', '-t', str(a.gap), str(gap))
    files, timings, t = [], [], 0.0
    for i, p in enumerate(paras, 1):
        seg = out / f'seg_{i:02d}.wav'
        if not seg.exists():
            print(f'缺第 {i} 段'); continue
        d = duration(seg)
        timings.append({'index': i, 'start': round(t, 3), 'end': round(t + d, 3), 'text': p})
        files.append(seg); t += d
        if i < len(paras):
            files.append(gap); t += a.gap
    concat(files, out / 'full.wav')
    to_mp3(out / 'full.wav', out / 'full.mp3')
    (out / 'timings.json').write_text(json.dumps(timings, ensure_ascii=False, indent=2), 'utf-8')
    print(f'全文 {t:.1f} 秒 → {out / "full.wav"}（试听用 full.mp3）')


def cmd_cand(a):
    paras = read_lines(a.text)
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    seeds = [int(s) for s in a.seeds.split(',')]
    lines = [int(x) for x in a.lines.split(',')] if a.lines else list(range(1, len(paras) + 1))
    ensure_server()
    beep = out / '_beep.wav'
    ff('-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono:d=0.5', '-f', 'lavfi', '-i', 'sine=f=880:d=0.15:r=24000',
       '-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono:d=0.5',
       '-filter_complex', '[1]volume=0.3[b];[0][b][2]concat=n=3:v=0:a=1', str(beep))
    order, files = [], []
    for n in lines:
        text = fix_text(paras[n - 1], a.allow_digits)
        for k, s in enumerate(seeds):
            name = f'第{n:02d}段-{chr(65 + k)}'
            wav = out / f'{name}.wav'
            if generate(text, s, wav):
                to_mp3(wav, out / f'{name}.mp3')
                order.append(f'{len(order) + 1}. {name}（seed {s}）')
                files += [wav, beep]
    concat(files, out / '_连着听.wav')
    to_mp3(out / '_连着听.wav', out / '连着听.mp3')
    (out / '_连着听.wav').unlink(); beep.unlink()
    (out / '清单.txt').write_text('连着听.mp3 里的顺序（每个之间嘀一声）：\n' + '\n'.join(order) + '\n', 'utf-8')
    print('\n'.join(order)); print(f'→ {out / "连着听.mp3"}')


def main():
    sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['全文', '候选'])
    ap.add_argument('text'); ap.add_argument('out')
    ap.add_argument('--only', default='')
    ap.add_argument('--seed', type=int, default=11)
    ap.add_argument('--gap', type=float, default=0.45, help='段与段之间的停顿秒数')
    ap.add_argument('--lines', default='', help='候选模式：要出候选的段号，默认全部')
    ap.add_argument('--seeds', default='11,23,37', help='候选模式：每段出几个版本就写几个 seed')
    ap.add_argument('--allow-digits', action='store_true')
    ap.add_argument('--英文加逗号', dest='comma', action='store_true', help='英文前后加逗号（旧做法，会卡壳）')
    ap.add_argument('--语速', dest='tempo', type=float, default=1.0, help='语速倍数，例如 1.12；短视频正常约每秒 5 个字')
    ap.add_argument('--停顿', dest='pause', type=float, default=0.35, help='句中停顿最长留多少秒')
    ap.add_argument('--语言', dest='lang', default='chinese', help='chinese 或 auto（中英混读建议 auto）')
    ap.add_argument('--原生语速', dest='speed', type=float, default=1.0, help='让模型自己按这个倍数说，比 --语速 自然')
    a = ap.parse_args()
    global COMMA, TEMPO, PAUSE
    global LANG, SPEED
    COMMA, TEMPO, PAUSE = a.comma, a.tempo, a.pause
    LANG = '' if a.lang == 'auto' else a.lang
    SPEED = a.speed
    (cmd_full if a.mode == '全文' else cmd_cand)(a)


if __name__ == '__main__':
    main()
