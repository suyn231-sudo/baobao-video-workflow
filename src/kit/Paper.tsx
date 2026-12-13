import React from 'react';
import {Img, interpolate, staticFile} from 'remotion';
import {cl, springAt} from './base';

// 剪纸风零件：逐格动画、纸片抖动、白边切割、撕边纸条、纸花徽章、胶带、纸张划场、纸纹

/** 0–1 伪随机：同一个 seed 永远得到同一个值（渲染可复现） */
export const rand = (seed: number) => {
	const x = Math.sin(seed * 12.9898 + 78.233) * 43758.5453;
	return x - Math.floor(x);
};

/** 逐格：帧号量化到每 n 帧一格（n=2 即 15 格/秒），定格动画感的来源 */
export const stepped = (frame: number, n = 2) => frame - (frame % n);

/**
 * 逐格弹簧进度 0→1。弹簧余波会拖很久（大位移时变成 1–5px 的慢漂，看着像抖），
 * 所以第 12–24 帧收拢到 1，之后纸片完全静止。
 */
export const paperSpring = (frame: number, start: number, damping = 11, stiffness = 200) => {
	const p = springAt(stepped(frame), start, damping, stiffness);
	return p + (1 - p) * interpolate(frame - start, [12, 24], [0, 1], cl);
};

/** 手摆纸片的小抖动：每 n 帧换一次，amp=1 约 ±0.4° / ±1px。默认不用（落定后保持静止） */
export const jitter = (frame: number, seed: number, amp = 1, n = 4) => {
	const k = Math.floor(frame / n);
	return {
		rot: (rand(seed * 31 + k) - 0.5) * 0.8 * amp,
		x: (rand(seed * 17 + k + 5) - 0.5) * 2 * amp,
		y: (rand(seed * 7 + k + 9) - 0.5) * 2 * amp,
	};
};

export const PAPER = {
	cream: '#fbf6ec',
	white: '#fffdf8',
	kraft: '#c49a6c',
	kraftDark: '#8f6440',
	ink: '#3b2414',
	gold: '#c8964f',
	shadow: 'drop-shadow(5px 9px 0 rgba(70,42,18,.22)) drop-shadow(2px 4px 6px rgba(60,36,16,.25))',
};

export const SERIF = '"Noto Serif SC", "Source Han Serif SC", "SimSun", serif';

/**
 * 透明 PNG → 剪纸人偶：外圈加一圈卡纸白边 + 纸片投影。
 * id 每期每个用法唯一；edge 白边宽（按显示尺寸的 px 算）。
 */
export const CutOut: React.FC<{id: string; src: string; width: number; edge?: number; color?: string; style?: React.CSSProperties}> = ({id, src, width, edge = 9, color = PAPER.white, style}) => (
	<>
		<svg width={0} height={0} style={{position: 'absolute'}}>
			<filter id={id} x="-8%" y="-8%" width="116%" height="116%" colorInterpolationFilters="sRGB">
				{/* 先把半透明毛边二值化，避免白边上出现散点 */}
				<feComponentTransfer in="SourceAlpha" result="a">
					<feFuncA type="discrete" tableValues="0 1" />
				</feComponentTransfer>
				<feMorphology in="a" operator="dilate" radius={edge} result="d" />
				<feFlood floodColor={color} />
				<feComposite in2="d" operator="in" result="border" />
				<feMerge>
					<feMergeNode in="border" />
					<feMergeNode in="SourceGraphic" />
				</feMerge>
			</filter>
		</svg>
		<Img src={staticFile(src)} style={{width, display: 'block', filter: `url(#${id}) ${PAPER.shadow}`, ...style}} />
	</>
);

/** 撕边矩形路径（w×h，四边按 seed 生成锯齿） */
export const tornRect = (w: number, h: number, seed: number, rough = 7, step = 16) => {
	const p: string[] = [];
	for (let x = 0; x <= w; x += step) p.push(`${x},${rand(seed + x) * rough}`);
	for (let y = step; y <= h; y += step) p.push(`${w - rand(seed + 500 + y) * rough},${y}`);
	for (let x = w - step; x >= 0; x -= step) p.push(`${x},${h - rand(seed + 1000 + x) * rough}`);
	for (let y = h - step; y > 0; y -= step) p.push(`${rand(seed + 1500 + y) * rough},${y}`);
	return `M${p.join(' L')} Z`;
};

/** 撕边纸条：放文字。宽高固定，children 居中 */
export const PaperStrip: React.FC<{w: number; h: number; color?: string; seed?: number; rough?: number; style?: React.CSSProperties; children?: React.ReactNode}> = ({
	w,
	h,
	color = PAPER.white,
	seed = 1,
	rough = 8,
	style,
	children,
}) => (
	<div style={{position: 'relative', width: w, height: h, filter: PAPER.shadow, ...style}}>
		<svg width={w} height={h} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
			<path d={tornRect(w, h, seed, rough)} fill={color} />
		</svg>
		<div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{children}</div>
	</div>
);

/** 纸花徽章（花边圆 + 内圈），children 放字 */
export const Rosette: React.FC<{r: number; color?: string; inner?: string; n?: number; children?: React.ReactNode}> = ({r, color = PAPER.gold, inner = PAPER.cream, n = 18, children}) => (
	<div style={{position: 'relative', width: r * 2, height: r * 2, filter: PAPER.shadow}}>
		<svg viewBox={`${-r} ${-r} ${r * 2} ${r * 2}`} width={r * 2} height={r * 2} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
			{new Array(n).fill(0).map((_, i) => {
				const a = (i / n) * Math.PI * 2;
				return <circle key={i} cx={Math.cos(a) * r * 0.86} cy={Math.sin(a) * r * 0.86} r={r * 0.2} fill={color} />;
			})}
			<circle r={r * 0.88} fill={color} />
			<circle r={r * 0.68} fill={inner} />
			<circle r={r * 0.6} fill="none" stroke={color} strokeWidth={3} strokeDasharray="6 6" />
		</svg>
		<div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>{children}</div>
	</div>
);

/** 半透明纸胶带（两端锯齿） */
export const Tape: React.FC<{w?: number; h?: number; rot?: number; color?: string; style?: React.CSSProperties}> = ({w = 170, h = 50, rot = 0, color = 'rgba(226,205,166,.82)', style}) => {
	const z = 7;
	const teeth = (x0: number, dir: number) => new Array(6).fill(0).map((_, i) => `${x0 + (i % 2 ? z * dir : 0)}px ${(h / 5) * i}px`);
	const poly = [...teeth(0, 1), ...teeth(w, -1).reverse()].join(',');
	return <div style={{position: 'absolute', width: w, height: h, background: color, clipPath: `polygon(${poly})`, rotate: `${rot}deg`, ...style}} />;
};

/**
 * 纸张划场：两层撕边纸从右往左扫过整屏。
 * 全屏被盖住的是 start + dur/2 那一格（逐格），换镜就放在这一帧。
 * 纸色别和背景同色，不然划场中段看起来像空屏。
 */
export const PaperWipe: React.FC<{frame: number; start: number; dur?: number; colors?: [string, string]}> = ({frame, start, dur = 16, colors = [PAPER.kraftDark, PAPER.kraft]}) => {
	const W = 2400;
	const p = interpolate(stepped(frame), [start, start + dur], [0, 1], cl);
	if (p <= 0 || p >= 1) {
		return null;
	}
	const left = 1920 - (1920 + W) * p;
	return (
		<>
			{colors.map((c, i) => (
				<svg key={c} width={W} height={1200} style={{position: 'absolute', left: left + (i === 0 ? -70 : 0), top: -60, filter: PAPER.shadow, overflow: 'visible'}}>
					<path d={tornRect(W, 1200, 40 + i * 9, 34, 26)} fill={c} />
				</svg>
			))}
		</>
	);
};

/** 前景地面：两层撕边纸压住画面下沿（人物下半身也藏在它后面） */
export const PaperGround: React.FC = () => (
	<>
		<svg width={2000} height={160} style={{position: 'absolute', left: -40, top: 975, filter: PAPER.shadow, overflow: 'visible'}}>
			<path d={tornRect(2000, 160, 11, 22, 30)} fill={PAPER.kraft} />
		</svg>
		<svg width={2000} height={120} style={{position: 'absolute', left: -40, top: 1022, filter: PAPER.shadow, overflow: 'visible'}}>
			<path d={tornRect(2000, 120, 23, 18, 26)} fill={PAPER.cream} />
		</svg>
	</>
);

/** 四芒金星（游戏里的阶位星）。lit=false 是压印的空位；空位放在深色纸上时加 onDark */
export const GoldStar: React.FC<{size: number; lit?: boolean; id?: string; onDark?: boolean}> = ({size, lit = true, id = 'gold-star', onDark = false}) => {
	const big = 'M0 -50 Q7 -7 50 0 Q7 7 0 50 Q-7 7 -50 0 Q-7 -7 0 -50 Z';
	const small = 'M0 -24 Q3 -3 24 0 Q3 3 0 24 Q-3 3 -24 0 Q-3 -3 0 -24 Z';
	return (
		<svg viewBox="-54 -54 108 108" width={size} height={size} style={{overflow: 'visible', display: 'block'}}>
			{lit ? (
				<>
					<defs>
						<linearGradient id={id} x1="0" y1="-1" x2="0" y2="1" gradientUnits="objectBoundingBox">
							<stop offset="0" stopColor="#fff3c4" />
							<stop offset="0.45" stopColor="#e2b45c" />
							<stop offset="1" stopColor="#a8742f" />
						</linearGradient>
					</defs>
					<path d={small} transform="rotate(45) scale(1.25)" fill="#f3d48a" stroke={PAPER.white} strokeWidth={5} paintOrder="stroke" />
					<path d={big} fill={`url(#${id})`} stroke={PAPER.white} strokeWidth={6} paintOrder="stroke" />
					<path d="M0 -50 Q7 -7 50 0 L0 0 Z M0 50 Q-7 7 -50 0 L0 0 Z" fill="rgba(255,250,225,.45)" />
				</>
			) : (
				<path
						d={big}
						fill={onDark ? 'rgba(251,246,236,.1)' : 'rgba(143,100,64,.16)'}
						stroke={onDark ? 'rgba(251,246,236,.55)' : 'rgba(143,100,64,.55)'}
						strokeWidth={onDark ? 3 : 4}
						strokeDasharray="5 4"
					/>
			)}
		</svg>
	);
};

/** 弹出进度：start 弹出，到 end 收起（不填 end 就一直留着） */
export const paperLife = (frame: number, start: number, end = Infinity) =>
	Math.max(0, paperSpring(frame, start, 8, 240) - (end === Infinity ? 0 : paperSpring(frame, end, 14, 200)));

/** 把进度变成“弹出”样式：缩放 + 没出现时完全隐藏 */
export const popIn = (p: number): React.CSSProperties => ({scale: String(p), opacity: p > 0.02 ? 1 : 0});

/** 小纸条标签：一行字的撕边纸条，宽度自己给 */
export const PaperChip: React.FC<{text: string; w: number; size?: number; color?: string; ink?: string; seed?: number}> = ({text, w, size = 40, color = PAPER.white, ink = PAPER.ink, seed = 1}) => (
	<PaperStrip w={w} h={size + 40} color={color} seed={seed} rough={6}>
		<div style={{fontFamily: SERIF, fontWeight: 900, fontSize: size, lineHeight: 1, color: ink, letterSpacing: 3, whiteSpace: 'nowrap'}}>{text}</div>
	</PaperStrip>
);

/** 全屏纸纹（极淡的颗粒，压在最上层，让各层像同一种纸） */
export const PaperGrain: React.FC<{opacity?: number}> = ({opacity = 0.09}) => (
	<svg width={1920} height={1080} style={{position: 'absolute', inset: 0, mixBlendMode: 'multiply', opacity, pointerEvents: 'none'}}>
		<filter id="paper-grain">
			<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves={2} seed={3} />
			<feColorMatrix values="0 0 0 0 0.45  0 0 0 0 0.32  0 0 0 0 0.2  0 0 0 1.4 -0.2" />
		</filter>
		<rect width="100%" height="100%" filter="url(#paper-grain)" />
	</svg>
);
