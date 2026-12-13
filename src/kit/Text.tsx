import React from 'react';
import {pop, T, THEME} from './base';

/**
 * 逐字打出 + 闪烁光标。start：第一个字出现的帧；every：每字间隔帧数。
 * 父元素负责定位；打完后光标消失。
 */
export const TypeText: React.FC<{frame: number; text: string; start: number; every?: number; size?: number; color?: string; caret?: string}> = ({
	frame,
	text,
	start,
	every = 6,
	size = 30,
	color = '#fff',
	caret = '#e9f7ef',
}) => {
	const chars = text.split('');
	const typed = chars.filter((_, i) => frame >= start + i * every).length;
	const caretOn = typed < chars.length && Math.floor(frame / 7) % 2 === 0;
	return (
		<div style={{display: 'flex', alignItems: 'center', gap: 4}}>
			{chars.slice(0, typed).map((c, i) => {
				const p = pop(frame, start + i * every, 9);
				return (
					<span key={i} style={{...T(size, color), scale: String(0.3 + 0.7 * p), translate: `0px ${(1 - p) * -size * 0.6}px`}}>
						{c}
					</span>
				);
			})}
			<div style={{width: Math.max(2, size / 10), height: size, borderRadius: 2, background: caret, opacity: caretOn ? 1 : 0}} />
		</div>
	);
};

/** 词组逐个弹出（如“效果 / 看得见”），可给某个词加荧光笔底。 */
export const WordPop: React.FC<{frame: number; words: string[]; starts: number[]; size?: number; colors?: string[]; mark?: number; gap?: number}> = ({
	frame,
	words,
	starts,
	size = 110,
	colors = [],
	mark,
	gap = 24,
}) => (
	<div style={{display: 'flex', justifyContent: 'center', gap}}>
		{words.map((w, i) => {
			const p = pop(frame, starts[i], 10);
			const m = mark === i ? Math.max(0, Math.min(1, (frame - starts[i] - 6) / 12)) : 0;
			return (
				<div key={i} style={{position: 'relative', scale: String(p), translate: `0px ${(1 - p) * 60}px`}}>
					{mark === i && <div style={{position: 'absolute', left: -10, right: -10, bottom: 2, height: size * 0.36, borderRadius: 20, background: THEME.gold, opacity: 0.55, transformOrigin: 'left', scale: `${m} 1`}} />}
					<span style={{position: 'relative', ...T(size, colors[i] ?? THEME.ink)}}>{w}</span>
				</div>
			);
		})}
	</div>
);
