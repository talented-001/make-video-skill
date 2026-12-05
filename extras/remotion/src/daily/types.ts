// 日更快模板：一条视频的数据格式。每条只写一个 episodes/<名字>.ts，素材放 public/daily/<名字>/。
// 时间一律用「秒」（整片时间）。先按估算写，配音后用 clauses.json 的真实时间改。

/** 右侧标签：到点弹出 */
export type Tag = { at: number; text: string; small?: string };

/** 截图卡：到点一张张叠上来；focus 到点画金框框重点（坐标是图片的百分比 0～1） */
export type ShotItem = { at: number; src: string; label?: string; /** 图片宽高比，默认 4:3 */ aspect?: number; focus?: { at: number; x: number; y: number; w: number; h: number; note?: string }[] };

/** 终端/日志：到点逐字打出一行 */
export type TermLine = { at: number; text: string; tone?: 'plain' | 'err' | 'ok' | 'dim' | 'cmd' };

/** 步骤/清单：到点点亮一行，可标成功、失败 */
export type StepItem = { at: number; text: string; note?: string; state?: 'ok' | 'fail' | 'warn' };

export type Block =
  | { kind: 'shots'; items: ShotItem[] }
  | { kind: 'terminal'; title: string; lines: TermLine[] }
  | { kind: 'steps'; title?: string; items: StepItem[] }
  | { kind: 'stat'; at: number; value: number; decimals?: number; unit: string; label: string; checks?: StepItem[] };

export type Page = {
  /** 左上小字，说这一页在讲哪一步 */
  kicker: string;
  /** 大标题，[[ ]] 包住的字是金色 */
  title: string;
  start: number;
  end: number;
  block: Block;
  /** 同一页里到点换成别的画面块（同一布局最多 6 秒，规矩第四节第 5 条） */
  then?: { at: number; block: Block }[];
  tags?: Tag[];
  /** 画面角落的小注（测试条件、示意说明等，不配音） */
  note?: string;
};

export type Sub = { a: number; b: number; text: string };

export type Episode = {
  /** 用哪套布景：每条换一套，相邻两条不重样 */
  skin: SkinId;
  /** 素材文件夹名：public/daily/<asset>/ */
  asset: string;
  pages: Page[];
  subs: Sub[];
  /** 片尾卡；len 是片尾卡占几秒（结尾那段配音比 5 秒长时设成它的长度 + 1） */
  end: { question: string; reply: string; replyHint?: string; len?: number };
  /** 配音文件（public 下的路径），没配音时不写 */
  voice?: { src: string; at: number };
};

export type SkinId = 'gridline' | 'film' | 'glass' | 'archive';
