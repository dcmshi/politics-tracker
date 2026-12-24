import type { Level } from '#lib/data/types.ts';
import type { ChartTheme } from './theme.svelte.ts';

/** Colour belongs to the thing shown, never to its rank, so filters do not repaint a chart. */
const LEVEL_SLOT: Record<Level, number> = { federal: 0, ontario: 1, toronto: 2 };

export const levelCssColor = (level: Level) => `var(--cat-${LEVEL_SLOT[level] + 1})`;

/**
 * Sector order for stacks. Slots run in reverse palette order: neighbours stay
 * colour-blind safe, and the biggest sectors avoid the three government colours.
 * Debt charges take the dark neutral (slot 8), told apart by lightness. Sectors
 * not listed share the grey "other" colour.
 */
const SECTOR_SLOT: Record<string, number> = {
	health: 7,
	education: 6,
	social_services_and_housing: 5,
	economy_and_jobs: 4,
	general_government: 3,
	public_safety_and_justice: 2,
	defence: 1,
	transportation_and_infrastructure: 0,
	debt_charges: 8
};
export const SECTOR_ORDER = Object.keys(SECTOR_SLOT);

/** Series that would otherwise take a government's colour by position. */
const OTHER_SLOT: Record<string, number> = { capital: 4 };

/** Keys drawn in the grey "other" colour. */
export const NEUTRAL_KEYS = new Set(['other', 'unknown', 'environment', 'culture_and_recreation']);

/** Palette slot, or null for grey. `index` applies to keys with no fixed colour. */
function slot(key: string, index: number): number | null {
	if (NEUTRAL_KEYS.has(key)) return null;
	const fixed = LEVEL_SLOT[key as Level] ?? SECTOR_SLOT[key] ?? OTHER_SLOT[key];
	if (fixed !== undefined) return fixed;
	return index < 8 ? index : null;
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
