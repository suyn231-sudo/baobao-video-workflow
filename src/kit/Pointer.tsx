import React from 'react';
import {interpolate} from 'remotion';
import {cl, inOutCubic, lerp, P, THEME} from './base';

export const Cursor: React.FC<{x: number; y: number; press?: number; op?: number; size?: number}> = ({x, y, press = 1, op = 1, size = 60}) => (
	<svg viewBox="0 0 60 80" style={{position: 'absolute', left: x - size * 0.1, top: y - size * 0.07, width: size, height: size * 1.33, scale: String(press), opacity: op, transformOrigin: '10% 5%'}}>
		<path d="M6 4 L6 64 L20 51 L30 74 L41 69 L31 47 L50 47 Z" fill="#fff" stroke={THEME.ink} strokeWidth={5} strokeLinejoin="round" />
	</svg>
);

export const ClickRing: React.FC<{x: number; y: number; p: number; size?: number; color?: string}> = ({x, y, p, size = 90, color = THEME.accent}) =>
	p > 0 && p < 1 ? (
		<div
			style={{
				position: 'absolute',
				left: x - size / 2,
				top: y - size / 2,
				width: size,
				height: size,
				borderRadius: size / 2,
				border: `6px solid ${color}`,
				opacity: (1 - p) * 0.9,
				scale: String(0.4 + p * 1.4),
			}}
		/>
	) : null;

/**
 * 光标从 from 移到 to，在 click 帧按下。返回的 x/y 就是光标尖端位置。
 *   const c = cursorPath(frame, {from: [tx + 400, ty + 300], to: [tx, ty], start: f, click: f + 20});
 *   <Cursor {...c} />  <ClickRing x={c.x} y={c.y} p={c.ring} />
 * leave：点击后多少帧开始淡出，不填则一直留着
 */
export const cursorPath = (frame: number, o: {from: P; to: P; start: number; click: number; leave?: number}) => {
	const t = interpolate(frame, [o.start, o.click], [0, 1], {...cl, easing: inOutCubic});
	const gone = o.leave === undefined ? 0 : interpolate(frame, [o.click + o.leave, o.click + o.leave + 8], [0, 1], cl);
	return {
		x: lerp(o.from[0], o.to[0], t),
		y: lerp(o.from[1], o.to[1], t),
		press: interpolate(frame, [o.click - 2, o.click + 1, o.click + 6], [1, 0.82, 1], cl),
		op: Math.min(1, t * 3) * (1 - gone),
		ring: interpolate(frame, [o.click, o.click + 16], [0, 1], cl),
	};
};
