import React from 'react';
import {AbsoluteFill, interpolate} from 'remotion';
import {cl, FULL, inCubic, outExpo, THEME} from './base';

// 暖色底：缓慢漂移的色块 + 斜向流动的点阵
export const Backdrop: React.FC<{frame: number; theme?: typeof THEME}> = ({frame, theme = THEME}) => {
	const off = (frame * 0.6) % 80;
	const blobs = [
		{x: 170, y: 150, r: 230, c: theme.blobs[0]},
		{x: 1770, y: 210, r: 260, c: theme.blobs[1]},
		{x: 1660, y: 970, r: 310, c: theme.blobs[0]},
		{x: 250, y: 990, r: 250, c: theme.blobs[1]},
		{x: 1000, y: 60, r: 130, c: theme.blobs[2]},
	];
	return (
		<svg viewBox="0 0 1920 1080" style={FULL}>
			<rect width={1920} height={1080} fill={theme.cream} />
			{blobs.map((b, i) => (
				<circle key={i} cx={b.x + Math.sin(frame / 50 + i) * 30} cy={b.y + Math.cos(frame / 60 + i * 2) * 20} r={b.r} fill={b.c} />
			))}
			{new Array(26).fill(0).map((_, x) =>
				new Array(15).fill(0).map((__, y) => <circle key={`${x}-${y}`} cx={x * 80 - 80 + off} cy={y * 80 - 80 + off} r={3} fill={theme.dot} />),
			)}
		</svg>
	);
};

/**
 * 镜头容器：[a, b] 之间显示，开头急掠进场，结尾甩出。
 * 相邻镜头请重叠 6 帧以上（下一镜 a ≤ 上一镜 b - 6），否则会出现只剩背景的空帧。
 * from / to：'right' | 'left' | 'up' | 'down'
 */
type Dir = 'right' | 'left' | 'up' | 'down';
const vec = (d: Dir): [number, number] => ({right: [1, 0], left: [-1, 0], up: [0, -1], down: [0, 1]})[d] as [number, number];

export const Scene: React.FC<{
	frame: number;
	range: [number, number];
	from?: Dir;
	to?: Dir;
	enterLen?: number;
	exitLen?: number;
	blur?: boolean;
	children: React.ReactNode;
}> = ({frame, range: [a, b], from = 'right', to = 'left', enterLen = 14, exitLen = 9, blur = true, children}) => {
	if (frame < a - 1 || frame > b + 1) {
		return null;
	}
	const i = interpolate(frame, [a, a + enterLen], [1, 0], {...cl, easing: outExpo});
	const o = interpolate(frame, [b - exitLen, b], [0, 1], {...cl, easing: inCubic});
	const [fx, fy] = vec(from);
	const [tx, ty] = vec(to);
	const x = fx * i * 1500 + tx * o * 1700;
	const y = fy * i * 1000 + ty * o * 1100;
	return <AbsoluteFill style={{translate: `${x}px ${y}px`, filter: blur && i + o > 0.01 ? `blur(${(i + o) * 16}px)` : undefined}}>{children}</AbsoluteFill>;
};
