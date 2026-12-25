import type { Level } from '#lib/data/types.ts';
import type { ChartTheme } from './theme.svelte.ts';

/**
 * Which colour token (app.css) each thing wears. Colour belongs to the thing shown, never
 * to its rank, so filters do not repaint a chart.
 *
 * - Teal, orange and purple mean Federal, Ontario and Toronto.
 * - Sectors have their own fixed colours.
 * - Everything else is one accent (`mark`) plus greys. Name a series here when it should
 *   not simply take its place in FALLBACK.
 */
const LEVEL_TOKEN: Record<Level, string> = { federal: 'cat-1', ontario: 'cat-2', toronto: 'cat-3' };

/**
 * Sector order for stacks. Slots run in reverse palette order: neighbours stay
 * colour-blind safe, and the biggest sectors avoid the three government colours.
 * Debt charges take the dark neutral, told apart by lightness.
 */
const SECTOR_TOKEN: Record<string, string> = {
	health: 'cat-8',
	education: 'cat-7',
	social_services_and_housing: 'cat-6',
	economy_and_jobs: 'cat-5',
	general_government: 'cat-4',
	public_safety_and_justice: 'cat-3',
	defence: 'cat-2',
	transportation_and_infrastructure: 'cat-1',
	debt_charges: 'cat-9'
};
export const SECTOR_ORDER = Object.keys(SECTOR_TOKEN);

/** Keys drawn in the grey "other" colour, and folded together in stacks. */
export const NEUTRAL_KEYS = new Set(['other', 'environment', 'culture_and_recreation']);

const SERIES_TOKEN: Record<string, string> = {
	spending: 'pair-1',
	expenses: 'pair-1',
	revenue: 'pair-2',
	capital: 'pair-2',
	non_competitive: 'mark',
	competitive: 'pair-2',
	advance_notice: 'pair-1',
	unknown: 'quiet',
	indexed: 'mark',
	listed: 'pair-2',
	// How long a tax has been owed: the oldest wears the accent.
	over_5_years: 'mark',
	'1_to_5_years': 'pair-1',
	under_1_year: 'pair-2'
};
/** For series named nowhere above, by position. */
const FALLBACK = ['mark', 'pair-1', 'pair-2', 'quiet'];

/** Every token a chart may ask for; design/theme.svelte.ts resolves them for canvas drawing. */
export const CHART_TOKENS = [...Array.from({ length: 9 }, (_, i) => `cat-${i + 1}`), 'cat-other', ...FALLBACK];

function token(key: string, index: number): string {
	if (NEUTRAL_KEYS.has(key)) return 'cat-other';
	return LEVEL_TOKEN[key as Level] ?? SECTOR_TOKEN[key] ?? SERIES_TOKEN[key] ?? FALLBACK[Math.min(index, FALLBACK.length - 1)];
}

/** For canvas drawing. */
export const seriesColor = (t: ChartTheme, key: string, index = 0): string => t.colors[token(key, index)];

/** The same colour for HTML and SVG. */
export const seriesCssColor = (key: string, index = 0): string => `var(--${token(key, index)})`;

export const levelCssColor = (level: Level) => seriesCssColor(level);

/** Black or white, whichever is easier to read on an rgb() fill. */
export function inkOn(rgb: string): string {
	const c = (rgb.match(/[\d.]+/g) ?? ['0', '0', '0']).slice(0, 3).map((v) => {
		const n = Number(v) / 255;
		return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4;
	});
	const lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
	return 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.05 ? '#ffffff' : '#0b0b0b';
}
