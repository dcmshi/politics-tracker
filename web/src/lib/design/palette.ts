import type { Level } from '#lib/data/types.ts';
import type { ChartTheme } from './theme.svelte.ts';

/** Colour belongs to the thing shown, never to its rank, so filters do not repaint a chart. */
const LEVEL_SLOT: Record<Level, number> = { federal: 0, ontario: 1, toronto: 2 };

export const levelCssColor = (level: Level) => `var(--cat-${LEVEL_SLOT[level] + 1})`;

/**
 * Sector order for stacks. Slots run in reverse palette order: neighbours stay
 * colour-blind safe, and the biggest sectors avoid the three government colours.
 * Sectors not listed share the neutral "other" colour.
 */
const SECTOR_SLOT: Record<string, number> = {
	health: 7,
	education: 6,
	social_protection: 5,
	economic_affairs: 4,
	general_public_services: 3,
	public_order_safety: 2,
	defence: 1,
	housing_community: 0
};
export const SECTOR_ORDER = Object.keys(SECTOR_SLOT);

/** Keys drawn in the neutral colour. */
export const NEUTRAL_KEYS = new Set(['other', 'unknown', 'environment', 'recreation_culture']);

/** Palette slot 0 to 7, or null for neutral. `index` applies to keys with no fixed colour. */
function slot(key: string, index: number): number | null {
	if (NEUTRAL_KEYS.has(key)) return null;
	const n = LEVEL_SLOT[key as Level] ?? SECTOR_SLOT[key] ?? index;
	return n < 8 ? n : null;
}

/** For canvas drawing. */
export function seriesColor(t: ChartTheme, key: string, index: number): string {
	const n = slot(key, index);
	return n === null ? t.other : t.cat[n];
}

/** The same colour for HTML. */
export function seriesCssColor(key: string, index: number): string {
	const n = slot(key, index);
	return n === null ? 'var(--cat-other)' : `var(--cat-${n + 1})`;
}

/** Black or white, whichever is easier to read on an rgb() fill. */
export function inkOn(rgb: string): string {
	const c = (rgb.match(/[\d.]+/g) ?? ['0', '0', '0']).slice(0, 3).map((v) => {
		const n = Number(v) / 255;
		return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4;
	});
	const lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
	return 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.05 ? '#ffffff' : '#0b0b0b';
}
