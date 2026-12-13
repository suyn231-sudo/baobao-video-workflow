import {FPS} from './base';

// 口播逐词时间（由 tools/pipeline.py align 生成到 src/timing/）
export type Word = {text: string; start: number; end: number};

/**
 * 按关键词取帧号，代替手排时间轴。
 *   const at = cues(WORDS);
 *   at('口令')          第一次说“口令”的开头帧
 *   at('口令', {nth: 1}) 第二次
 *   at('楼梯', {end: true, offset: 4}) 说完“楼梯”后 4 帧
 * 关键词按去掉空格和标点后的连续文字匹配，可跨词。找不到会直接报错，避免静默错位。
 */
export const cues = (words: Word[]) => {
	const chars: {c: string; start: number; end: number}[] = [];
	for (const w of words) {
		const clean = w.text.replace(/[\s，。、！？,.!?“”"'：:；;（）()]/g, '');
		const n = clean.length;
		clean.split('').forEach((c, i) => {
			const s = w.start + ((w.end - w.start) * i) / Math.max(1, n);
			const e = w.start + ((w.end - w.start) * (i + 1)) / Math.max(1, n);
			chars.push({c, start: s, end: e});
		});
	}
	const text = chars.map((x) => x.c).join('');
	const norm = (s: string) => s.replace(/\s/g, '');
	return (keyword: string, opt: {nth?: number; end?: boolean; offset?: number} = {}) => {
		const k = norm(keyword);
		let idx = -1;
		for (let i = 0; i <= (opt.nth ?? 0); i++) {
			idx = text.indexOf(k, idx + 1);
			if (idx < 0) {
				throw new Error(`口播里找不到“${keyword}”（第 ${(opt.nth ?? 0) + 1} 次）。转写文本：${text}`);
			}
		}
		const sec = opt.end ? chars[idx + k.length - 1].end : chars[idx].start;
		return Math.round(sec * FPS) + (opt.offset ?? 0);
	};
};

// 落点震动：hits = [[帧, 幅度], ...]
export const shakeAt = (frame: number, hits: [number, number][]) => {
	let v = 0;
	for (const [f, amp] of hits) {
		if (frame >= f) {
			v += amp * Math.exp(-(frame - f) / 4) * Math.sin((frame - f) * 2.4);
		}
	}
	return v;
};
