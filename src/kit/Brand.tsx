import React from 'react';
import {interpolate} from 'remotion';
import {cl, FONT, springAt, T, THEME} from './base';

/**
 * 渐变大胶囊（品牌名、标题）。enter：开始帧；从右侧急掠进场并带速度线。
 * icon 可传任意 SVG/元素，children 可放 Badge 角标。
 */
export const Banner: React.FC<{frame: number; enter: number; text: string; size?: number; grad?: string; icon?: React.ReactNode; whip?: boolean; children?: React.ReactNode}> = ({
	frame,
	enter,
	text,
	size = 150,
	grad = THEME.accentGrad,
	icon,
	whip = true,
	children,
}) => {
	if (frame < enter - 1) {
		return null;
	}
	const w = whip ? interpolate(frame, [enter, enter + 7], [1, 0], cl) : 0;
	const settle = whip ? interpolate(frame, [enter + 7, enter + 30], [1, 0], cl) : 0;
	const lines = whip ? interpolate(frame, [enter, enter + 5, enter + 22], [0, 1, 0], cl) : 0;
	const p = whip ? 1 : springAt(frame, enter, 12, 160);
	return (
		<div style={{position: 'relative', translate: `${w * 1500 - settle * 50}px 0px`, filter: w > 0.01 ? `blur(${w * 14}px)` : undefined, scale: String(0.2 + 0.8 * p), opacity: Math.min(1, p * 2)}}>
			{lines > 0 && (
				<svg viewBox="0 0 900 236" style={{position: 'absolute', left: '92%', top: 0, width: 900, height: 236, opacity: lines}}>
					{[30, 70, 118, 160, 204].map((y, i) => (
						<line key={y} x1={20 + i * 30} y1={y} x2={420 + ((i * 170) % 380)} y2={y} stroke={i % 2 ? THEME.accent : THEME.gold} strokeWidth={12 - i} strokeLinecap="round" />
					))}
				</svg>
			)}
			<div style={{position: 'relative', display: 'flex', alignItems: 'center', gap: size * 0.17, padding: `${size * 0.27}px ${size * 0.56}px ${size * 0.31}px ${icon ? size * 0.4 : size * 0.56}px`, borderRadius: size, background: grad, boxShadow: '0 24px 60px rgba(10,143,80,.35)'}}>
				{icon}
				<span style={{...T(size, '#fff'), textShadow: '0 6px 0 rgba(0,0,0,.18)'}}>{text}</span>
			</div>
			{children}
		</div>
	);
};

/** 闪电图标（Banner 的 icon 示例） */
export const Bolt: React.FC<{size?: number}> = ({size = 128}) => (
	<svg viewBox="-40 -64 80 128" width={size * 0.625} height={size}>
		<path d="M12 -60 L-32 8 H-2 L-14 60 L34 -14 H4 Z" fill="#fff" stroke="#fff" strokeWidth={6} strokeLinejoin="round" />
	</svg>
);

/** 结尾要点回顾：一排“键 值”小卡，从下方依次弹上来。 */
export const RecapChips: React.FC<{frame: number; start: number; items: [string, string][]; stagger?: number}> = ({frame, start, items, stagger = 6}) => (
	<div style={{display: 'flex', justifyContent: 'center', gap: 28}}>
		{items.map(([k, v], i) => {
			const p = springAt(frame, start + i * stagger, 13, 200);
			return (
				<div
					key={k + v}
					style={{
						display: 'flex',
						alignItems: 'baseline',
						gap: 14,
						padding: '18px 34px 22px',
						borderRadius: 50,
						background: '#fff',
						border: `5px solid ${THEME.accentLight}`,
						boxShadow: THEME.shadow,
						translate: `0px ${(1 - p) * 220}px`,
						opacity: Math.min(1, p * 2),
					}}
				>
					<span style={T(38, '#a08766')}>{k}</span>
					<span style={T(48, THEME.accentDark)}>{v}</span>
				</div>
			);
		})}
	</div>
);

/** 圆形对勾，p：弹出；ring：外圈扩散 0→1 */
export const Check: React.FC<{size: number; p: number; ring?: number; color?: string}> = ({size, p, ring = 1, color = THEME.accent}) => (
	<div style={{position: 'relative', width: size, height: size, flexShrink: 0}}>
		<div style={{position: 'absolute', inset: -size * 0.3, borderRadius: '50%', border: `6px solid ${color}`, opacity: ring < 1 ? (1 - ring) * 0.8 : 0, scale: String(0.6 + ring * 0.6)}} />
		<svg viewBox="-50 -50 100 100" style={{position: 'absolute', inset: 0, scale: String(p)}}>
			<circle r={46} fill={color} stroke="#fff" strokeWidth={6} />
			<path d="M-20 0 L-6 15 L22 -15" fill="none" stroke="#fff" strokeWidth={11} strokeLinecap="round" strokeLinejoin="round" />
		</svg>
	</div>
);

/** 四角星闪光，放在 <svg> 里用 */
export const Sparkle: React.FC<{x: number; y: number; s: number; color?: string}> = ({x, y, s, color = THEME.gold}) => (
	<path d="M0 -16 Q3 -3 16 0 Q3 3 0 16 Q-3 3 -16 0 Q-3 -3 0 -16 Z" transform={`translate(${x} ${y}) scale(${s})`} fill={color} />
);

/** 一圈向外散开的闪光（落点强调） */
export const Burst: React.FC<{frame: number; start: number; cx: number; cy: number; r?: number; n?: number}> = ({frame, start, cx, cy, r = 380, n = 10}) => {
	const p = interpolate(frame, [start, start + 22], [0, 1], cl);
	if (p <= 0 || p >= 1) {
		return null;
	}
	return (
		<svg viewBox="0 0 1920 1080" style={{position: 'absolute', inset: 0, width: '100%', height: '100%', fontFamily: FONT}}>
			{new Array(n).fill(0).map((_, i) => {
				const a = (i / n) * Math.PI * 2 + 0.3;
				const d = r + p * 260;
				return <Sparkle key={i} x={cx + Math.cos(a) * d * 1.4} y={cy + Math.sin(a) * d * 0.7} s={1.6 * (1 - p)} />;
			})}
		</svg>
	);
};
