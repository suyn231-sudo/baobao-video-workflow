import React from 'react';
import {P, T, THEME} from './base';

/** 白底金边标签，x/y 为中心点。p：弹出进度（springAt 的结果）。 */
export const Tag: React.FC<{x: number; y: number; text: string; p: number; rot?: number; size?: number; color?: string; border?: string}> = ({
	x,
	y,
	text,
	p,
	rot = -4,
	size = 38,
	color = THEME.accentDark,
	border = THEME.gold,
}) =>
	p > 0.001 ? (
		<div style={{position: 'absolute', left: x, top: y, translate: '-50% -50%', rotate: `${rot}deg`, scale: String(p), opacity: Math.min(1, p * 2)}}>
			<div style={{padding: `${size * 0.26}px ${size * 0.7}px ${size * 0.37}px`, borderRadius: size, background: '#fff', border: `${Math.max(4, size / 8)}px solid ${border}`, boxShadow: THEME.shadow, ...T(size, color)}}>
				{text}
			</div>
		</div>
	) : null;

/**
 * 引线标注：从标签位置 at 拉一条线到目标 to，线到头后落一个圆点。
 * line：引线进度 0→1；p：标签弹出进度。坐标与父容器同一坐标系。
 */
export const Callout: React.FC<{at: P; to: P; text: string; line: number; p: number; rot?: number; size?: number; color?: string}> = ({at, to, text, line, p, rot = -4, size = 52, color = THEME.gold}) => (
	<>
		<svg style={{position: 'absolute', left: 0, top: 0, width: 1, height: 1, overflow: 'visible'}}>
			{line > 0 && (
				<>
					<line x1={at[0]} y1={at[1]} x2={at[0] + (to[0] - at[0]) * line} y2={at[1] + (to[1] - at[1]) * line} stroke={color} strokeWidth={6} strokeLinecap="round" />
					{line >= 1 && <circle cx={to[0]} cy={to[1]} r={10} fill={color} stroke="#fff" strokeWidth={4} />}
				</>
			)}
		</svg>
		<Tag x={at[0]} y={at[1]} text={text} p={p} rot={rot} size={size} border={color} />
	</>
);

/** 斜贴角标（如“推荐”“老牌加速器”）：大→小砸下来。left/top 相对父元素。 */
export const Badge: React.FC<{text: string; p: number; left: number; top: number; rot?: number; size?: number; bg?: string; color?: string}> = ({
	text,
	p,
	left,
	top,
	rot = -10,
	size = 56,
	bg = THEME.gold,
	color = THEME.goldInk,
}) => (
	<div
		style={{
			position: 'absolute',
			left,
			top,
			padding: `${size * 0.18}px ${size * 0.55}px ${size * 0.26}px`,
			borderRadius: size,
			background: bg,
			border: '6px solid #fff',
			boxShadow: THEME.shadow,
			...T(size, color),
			rotate: `${rot}deg`,
			scale: String(p > 0.001 ? 1.8 - 0.8 * p : 0),
		}}
	>
		{text}
	</div>
);

/** 画面左下角的出处小条，如“软件内 · 口令兑换”“官方截图”。 */
export const Caption: React.FC<{text: string; p?: number; x?: number; y?: number; dot?: string}> = ({text, p = 1, x = 96, y = 976, dot = THEME.accent}) => (
	<div
		style={{
			position: 'absolute',
			left: x,
			top: y,
			display: 'flex',
			alignItems: 'center',
			gap: 16,
			padding: '12px 30px 16px',
			borderRadius: 40,
			background: 'rgba(255,255,255,.94)',
			boxShadow: THEME.shadow,
			opacity: p,
			translate: `0px ${(1 - p) * 40}px`,
			...T(36),
		}}
	>
		<span style={{width: 16, height: 16, borderRadius: 8, background: dot}} />
		{text}
	</div>
);
