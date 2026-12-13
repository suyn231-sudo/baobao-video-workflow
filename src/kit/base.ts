import type React from 'react';
import {Easing, interpolate, spring} from 'remotion';

// 零件库公共基础：帧率、缓动、配色、文字样式
export const FPS = 30;
export const cl = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const outExpo = Easing.bezier(0.16, 1, 0.3, 1);
export const inCubic = Easing.in(Easing.cubic);
export const inOutCubic = Easing.inOut(Easing.cubic);

export type P = [number, number];
export type Box = [number, number, number, number];

export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const clamp01 = (v: number) => Math.max(0, Math.min(1, v));

// 0→1 的弹出（带一点回弹）
export const pop = (frame: number, start: number, damping = 14) => spring({frame: frame - start, fps: FPS, config: {damping, stiffness: 180, mass: 0.8}});

export const springAt = (frame: number, start: number, damping = 10, stiffness = 220) => spring({frame: frame - start, fps: FPS, config: {damping, stiffness}});

// 区间内 0→1，默认 outExpo
export const ramp = (frame: number, a: number, b: number, easing = outExpo) => interpolate(frame, [a, b], [0, 1], {...cl, easing});

// 默认暖色主题；每期可整套替换
export const THEME = {
	cream: '#fff6e6',
	ink: '#4a3222',
	gold: '#f4b638',
	goldInk: '#7a4a06',
	red: '#e5574b',
	accent: '#14b86a',
	accentDark: '#0a8f50',
	accentLight: '#d4f2e0',
	accentGrad: 'linear-gradient(135deg, #2bd987 0%, #10b064 55%, #0a8f50 100%)',
	blobs: ['#fde6c2', '#e2f4e6', '#fff0d6'],
	dot: '#efd9b2',
	shadow: '0 20px 50px rgba(110,70,30,.18)',
};
export type Theme = typeof THEME;

export const FONT = '"Microsoft YaHei", "PingFang SC", sans-serif';

export const T = (size: number, color: string = THEME.ink): React.CSSProperties => ({
	fontFamily: FONT,
	fontWeight: 900,
	fontSize: size,
	lineHeight: 1,
	color,
	whiteSpace: 'nowrap',
});

export const FULL: React.CSSProperties = {position: 'absolute', inset: 0, width: '100%', height: '100%'};
