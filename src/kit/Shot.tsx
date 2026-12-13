import React from 'react';
import {Img, staticFile} from 'remotion';
import {Box, FULL, P, THEME} from './base';

// 截图坐标换算：原图像素 → 截图窗口内的 CSS 像素
export type ShotMap = {
	x: (ix: number) => number;
	y: (iy: number) => number;
	pt: (p: P) => P;
	center: (b: Box) => P;
	/** 窗口内部宽高（CSS 像素） */
	w: number;
	h: number;
	/** 原图尺寸 */
	iw: number;
	ih: number;
};

/**
 * 白框截图窗口。
 *  size：原图像素 [宽, 高]（用 tools/坐标标注.html 量到的同一张图）
 *  cx, cy：窗口中心在画面上的位置；w：窗口宽度，高度按原图比例算
 *  zoom + zoomAt：以原图上某点为中心放大（例如推近到按钮）
 *  children 可以是函数，拿到坐标换算 m，再往上叠光标、标签等
 */
export const Shot: React.FC<{
	src: string;
	size: P;
	cx: number;
	cy: number;
	w: number;
	rot?: number;
	opacity?: number;
	zoom?: number;
	zoomAt?: P;
	style?: React.CSSProperties;
	children?: React.ReactNode | ((m: ShotMap) => React.ReactNode);
}> = ({src, size, cx, cy, w, rot = 0, opacity = 1, zoom = 1, zoomAt, style, children}) => {
	const pad = 10;
	const h = w * (size[1] / size[0]);
	const iw = w - pad * 2;
	const ih = h - pad * 2;
	const m: ShotMap = {
		x: (ix) => (ix / size[0]) * iw,
		y: (iy) => (iy / size[1]) * ih,
		pt: ([ix, iy]) => [(ix / size[0]) * iw, (iy / size[1]) * ih],
		center: (b) => [(((b[0] + b[2]) / 2) / size[0]) * iw, (((b[1] + b[3]) / 2) / size[1]) * ih],
		w: iw,
		h: ih,
		iw: size[0],
		ih: size[1],
	};
	const origin = zoomAt ? `${m.x(zoomAt[0]) + pad}px ${m.y(zoomAt[1]) + pad}px` : 'center';
	return (
		<div
			style={{
				position: 'absolute',
				left: cx - w / 2,
				top: cy - h / 2,
				width: w,
				height: h,
				rotate: `${rot}deg`,
				opacity,
				scale: String(zoom),
				transformOrigin: origin,
				borderRadius: 26,
				background: '#fff',
				padding: pad,
				boxSizing: 'border-box',
				boxShadow: '0 30px 70px rgba(110,70,30,.28)',
				...style,
			}}
		>
			<div style={{position: 'relative', width: '100%', height: '100%', borderRadius: 18, overflow: 'hidden', background: '#0d181c'}}>
				<Img src={staticFile(src)} style={{width: '100%', height: '100%', objectFit: 'cover', display: 'block'}} />
				{typeof children === 'function' ? children(m) : children}
			</div>
		</div>
	);
};

/** 在截图上压暗，只留一个框亮着，并给一点暖光。坐标用原图像素。 */
export const Spotlight: React.FC<{size: P; box: Box; dim: number; pad?: number; rx?: number; glow?: boolean}> = ({size, box, dim, pad = 26, rx = 30, glow = true}) => {
	const id = `spot-${box.join('-')}`;
	const [x0, y0, x1, y1] = box;
	return (
		<svg viewBox={`0 0 ${size[0]} ${size[1]}`} preserveAspectRatio="none" style={FULL}>
			<defs>
				<radialGradient id={`${id}-g`}>
					<stop offset="0" stopColor="#ffd79a" stopOpacity={0.5} />
					<stop offset="1" stopColor="#ffd79a" stopOpacity={0} />
				</radialGradient>
				<mask id={id}>
					<rect x={0} y={0} width={size[0]} height={size[1]} fill="#fff" />
					<rect x={x0 - pad} y={y0 - pad} width={x1 - x0 + pad * 2} height={y1 - y0 + pad * 2} rx={rx} fill="#000" />
				</mask>
			</defs>
			<rect x={0} y={0} width={size[0]} height={size[1]} fill="#000" opacity={dim} mask={`url(#${id})`} />
			{glow && <ellipse cx={(x0 + x1) / 2} cy={(y0 + y1) / 2} rx={(x1 - x0) * 1.3 + 120} ry={(y1 - y0) * 1.3 + 80} fill={`url(#${id}-g)`} opacity={dim * 1.4} />}
		</svg>
	);
};

/**
 * 描边圈：draw 0→1 描出来，pulse 0→1 向外扩一圈。坐标用原图像素。
 * 例：draw = ramp(frame, f, f + 14)；pulse = interpolate(frame, [f + 14, f + 30], [0, 1], cl)
 */
export const DrawRing: React.FC<{size: P; box: Box; draw: number; pulse?: number; pad?: number; rx?: number; color?: string; width?: number}> = ({
	size,
	box,
	draw,
	pulse = 0,
	pad = 18,
	rx = 26,
	color = THEME.gold,
	width = 8,
}) => {
	const [x0, y0, x1, y1] = box;
	const bw = x1 - x0 + pad * 2;
	const bh = y1 - y0 + pad * 2;
	const grow = Math.max(bw, bh) * 0.35 * pulse;
	return (
		<svg viewBox={`0 0 ${size[0]} ${size[1]}`} preserveAspectRatio="none" style={FULL}>
			{draw > 0 && (
				<rect
					x={x0 - pad}
					y={y0 - pad}
					width={bw}
					height={bh}
					rx={rx}
					fill="none"
					stroke={color}
					strokeWidth={width}
					pathLength={1}
					strokeDasharray="1 1"
					strokeDashoffset={1 - draw}
				/>
			)}
			{pulse > 0 && pulse < 1 && (
				<rect x={x0 - pad - grow} y={y0 - pad - grow} width={bw + grow * 2} height={bh + grow * 2} rx={rx + 4} fill="none" stroke={color} strokeWidth={width - 1} opacity={(1 - pulse) * 0.85} />
			)}
		</svg>
	);
};

/** 盖掉截图上的一块（例如输入框里的占位文字），再往上叠自己的内容。坐标用原图像素。 */
export const Patch: React.FC<{size: P; box: Box; color: string; p?: number; rx?: number}> = ({size, box, color, p = 1, rx = 10}) => (
	<svg viewBox={`0 0 ${size[0]} ${size[1]}`} preserveAspectRatio="none" style={FULL}>
		<rect x={box[0]} y={box[1]} width={box[2] - box[0]} height={box[3] - box[1]} rx={rx} fill={color} opacity={p} />
	</svg>
);
