# 计时（2026-12-03 加，学“找耗时”：每条记各步用了多久，做满 5 条看每天 2 小时卡在哪一步，再决定把哪步做成脚本）
#
# 用法（系统 python）：
#   python 计时.py <作品文件夹> <阶段> 开始
#   python 计时.py <作品文件夹> <阶段> 结束 [备注]
#   python 计时.py <作品文件夹> 汇总              —— 这一条各阶段用时
#   python 计时.py 全部汇总 [根文件夹，默认环境变量 MAKE_VIDEO_HOME 或当前文件夹]   —— 所有作品的 耗时.csv 合起来，按阶段算平均
# 阶段名用固定的几个，方便跨条比较：定方向 / 等用户挑方向 / 写稿 / 等用户挑稿 / 画面 / 等用户看样片 / 配音 / 音效 / 渲染 / 检查 / 改片 / 发布材料（12-04 加了定方向、等用户挑方向、等用户看样片）
# “等用户”的阶段单独记，它不算制作耗时，但算进用户的每天 2 小时里。
import csv
import datetime as dt
import glob
import os
import sys

STAGES = ['定方向', '等用户挑方向', '写稿', '等用户挑稿', '画面', '等用户看样片', '配音', '音效', '渲染', '检查', '改片', '发布材料']


def now():
    return dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def spans(rows):
    """把开始/结束配对，返回 [(阶段, 秒数, 备注)]；没结束的不算。"""
    open_, out = {}, []
    for r in rows:
        t = dt.datetime.strptime(r['时间'], '%Y-%m-%d %H:%M:%S')
        if r['动作'] == '开始':
            open_[r['阶段']] = t
        elif r['动作'] == '结束' and r['阶段'] in open_:
            out.append((r['阶段'], (t - open_.pop(r['阶段'])).total_seconds(), r.get('备注', '')))
    return out


def fmt(s):
    m = int(round(s / 60))
    return f'{m // 60} 小时 {m % 60} 分' if m >= 60 else f'{m} 分'


def summary(rows, title):
    tot = {}
    for st, s, _ in spans(rows):
        tot[st] = tot.get(st, 0) + s
    if not tot:
        print(f'{title}：还没有完整的开始/结束记录')
        return
    allsec = max(1, sum(tot.values()))
    print(f'{title}：共 {fmt(allsec)}')
    for st, s in sorted(tot.items(), key=lambda x: -x[1]):
        print(f'  {st:<6} {fmt(s):>10}  {s / allsec * 100:4.0f}%')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if a and a[0] == '全部汇总':
        root = a[1] if len(a) > 1 else os.environ.get('MAKE_VIDEO_HOME', os.getcwd())
        files = glob.glob(os.path.join(root, '**', '耗时.csv'), recursive=True)
        per = {}
        for f in files:
            for st, s, _ in spans(load(f)):
                per.setdefault(st, []).append(s)
        print(f'共 {len(files)} 条作品有耗时记录')
        for st, v in sorted(per.items(), key=lambda x: -sum(x[1]) / len(x[1])):
            print(f'  {st:<6} 平均 {fmt(sum(v) / len(v)):>10}（{len(v)} 次）')
        return
    if len(a) < 2:
        print(__doc__ or '用法见文件开头')
        return 1
    folder, stage = a[0], a[1]
    path = os.path.join(folder, '耗时.csv')
    if stage == '汇总':
        summary(load(path), os.path.basename(os.path.normpath(folder)))
        return
    act = a[2] if len(a) > 2 else '开始'
    if stage not in STAGES:
        print(f'提醒：阶段名“{stage}”不在固定列表里（{"/".join(STAGES)}），照样记下了')
    new = not os.path.exists(path)
    with open(path, 'a', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['时间', '阶段', '动作', '备注'])
        w.writerow([now(), stage, act, ' '.join(a[3:])])
    print(f'已记：{stage} {act}')


if __name__ == '__main__':
    sys.exit(main())
