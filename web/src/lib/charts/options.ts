import type { Grain } from '#lib/data/types.ts';
import type { ChartTheme } from '#lib/design/theme.svelte.ts';

/** What a screen reader says for a chart: the kind, the finding (or the topic), then how to read it. */
export const altText = (kind: string, title: string, block: { headline?: string | null } | null | undefined, description: string) =>
	`${kind}. ${block?.headline ? `${block.headline}. ` : ''}${title}. ${description}`;

/** Tooltips are HTML, and names in them come from published data: always escape. */
export const esc = (s: unknown) =>
	String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export const swatch = (color: string) =>
	`<span style="display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;background:${color}"></span>`;

/** A tooltip row. `name` and `value` are escaped here. */
export const tipRow = (name: string, value: string, color?: string) =>
	`<div style="display:flex;justify-content:space-between;gap:20px"><span>${color ? swatch(color) : ''}${esc(name)}</span><b style="font-variant-numeric:tabular-nums">${esc(value)}</b></div>`;

export const tipTitle = (text: string) => `<div style="font-weight:650;margin-bottom:4px">${esc(text)}</div>`;

export const tooltip = (t: ChartTheme) => ({
	backgroundColor: t.surface,
	borderColor: t.axis,
	borderWidth: 1,
	padding: [8, 12],
	confine: true,
	textStyle: { color: t.ink, fontFamily: t.font, fontSize: 13 }
});

export const legend = (t: ChartTheme) => ({
	type: 'scroll' as const,
	top: 0,
	left: 0,
	icon: 'roundRect',
	itemWidth: 12,
	itemHeight: 12,
	itemGap: 16,
	textStyle: { color: t.ink, fontFamily: t.font, fontSize: 13 },
	pageTextStyle: { color: t.ink2 },
	pageIconColor: t.ink,
	pageIconInactiveColor: t.axis,
	inactiveColor: t.axis
});

export const axisLabel = (t: ChartTheme) => ({ color: t.ink2, fontFamily: t.font, fontSize: 12 });

export const valueAxis = (t: ChartTheme, format: (v: number) => string) => ({
	type: 'value' as const,
	splitNumber: 4,
	axisLabel: { ...axisLabel(t), formatter: format },
	axisLine: { show: false },
	axisTick: { show: false },
	splitLine: { lineStyle: { color: t.rule, width: 1 } }
});

export const timeAxis = (t: ChartTheme, grain: Grain) => ({
	type: 'time' as const,
	// Yearly data gets no month ticks.
	minInterval: grain === 'year' ? 365 * 24 * 3600 * 1000 : undefined,
	axisLabel: { ...axisLabel(t), hideOverlap: true, formatter: { year: '{yyyy}', month: '{MMM} {yyyy}', day: '' } },
	axisLine: { lineStyle: { color: t.axis } },
	axisTick: { lineStyle: { color: t.axis } },
	splitLine: { show: false }
});
