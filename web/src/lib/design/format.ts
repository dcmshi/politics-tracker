import type { Grain, IsoDate, Unit } from '#lib/data/types.ts';

const MINUS = '\u2212';
const DASH = '\u2013';
/** Shown wherever a value is null. */
export const NO_VALUE = '\u2014';

type Maybe<T> = T | null | undefined;

const cad0 = new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD', maximumFractionDigits: 0 });
const cad2 = new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD' });
const num = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 1 });

const ok = (v: Maybe<number>): v is number => typeof v === 'number' && Number.isFinite(v);
const signed = (v: number, text: string) => (v < 0 ? MINUS + text : text);

/** $1.2B, $340M, $45.2K, $812. Three significant figures at most. */
export function cadCompact(v: Maybe<number>): string {
	if (!ok(v)) return NO_VALUE;
	const abs = Math.abs(v);
	const units: [number, string][] = [
		[1e12, 'T'],
		[1e9, 'B'],
		[1e6, 'M'],
		[1e3, 'K']
	];
	for (let i = 0; i < units.length; i++) {
		const [size, suffix] = units[i];
		// 999,950 would round to "$1000K"; show it in the next unit up instead.
		if (abs >= size * 0.9995) {
			const n = abs / size;
			const text = n >= 99.95 ? n.toFixed(0) : n.toFixed(1).replace(/\.0$/, '');
			return signed(v, `$${text}${suffix}`);
		}
	}
	return signed(v, `$${abs.toFixed(0)}`);
}

/** $1,234,567 — or $170,588.60 when `cents` is set. */
export function cadFull(v: Maybe<number>, cents = false): string {
	if (!ok(v)) return NO_VALUE;
	return signed(v, (cents ? cad2 : cad0).format(Math.abs(v)));
}

/** Input is a fraction: 0.123 becomes 12.3%. */
export function percent(v: Maybe<number>, digits = 1): string {
	if (!ok(v)) return NO_VALUE;
	return signed(v, `${(Math.abs(v) * 100).toFixed(digits)}%`);
}

/** Signed change, e.g. +4.2%. Input is a fraction. */
export function percentChange(v: Maybe<number>): string {
	if (!ok(v)) return NO_VALUE;
	return v > 0 ? `+${percent(v)}` : percent(v);
}

export function number(v: Maybe<number>): string {
	return ok(v) ? signed(v, num.format(Math.abs(v))) : NO_VALUE;
}

/** Minutes with a fraction: 14.8 becomes 14 min 48 s. */
function clock(v: Maybe<number>): string {
	if (!ok(v)) return NO_VALUE;
	const seconds = Math.round(v * 60);
	return seconds % 60 ? `${Math.floor(seconds / 60)} min ${seconds % 60} s` : `${seconds / 60} min`;
}

/** Format a value by its unit; compact by default, full for tooltips and tables. */
export function byUnit(v: Maybe<number>, unit: Unit, full = false): string {
	if (unit === 'cad') return full ? cadFull(v) : cadCompact(v);
	if (unit === 'cad_each') return cadFull(v, true);
	if (unit === 'minutes') return clock(v);
	if (unit === 'percent') return percent(v, full ? 1 : 0);
	// A difference between two shares: 0.242 is "24.2 points".
	if (unit === 'points') return ok(v) ? `${number(v * 100)} points` : NO_VALUE;
	if (unit === 'times') return ok(v) ? `${number(v)} times` : NO_VALUE;
	// Millions of trips or people: written out they are too wide for an axis or a card.
	if (!full && ok(v) && Math.abs(v) >= 1e6) return `${number(v / 1e6)}M`;
	return number(v);
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** Read the date parts directly: `new Date('2025-04-01')` shifts a day in Canadian time zones. */
function parts(iso: string): [number, number, number] | null {
	const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
	return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
}

/** Apr 1, 2025 */
export function date(iso: Maybe<IsoDate>): string {
	const p = iso ? parts(iso) : null;
	return p ? `${MONTHS[p[1] - 1]} ${p[2]}, ${p[0]}` : NO_VALUE;
}

/**
 * Names the period that starts on `iso`: "Apr 2025", "Apr–Jun 2025", "2025",
 * or "2025–26" for a fiscal year that starts in April.
 */
export function period(iso: Maybe<IsoDate>, grain: Grain): string {
	const p = iso ? parts(iso) : null;
	if (!p) return NO_VALUE;
	const [y, m] = p;
	if (grain === 'month') return `${MONTHS[m - 1]} ${y}`;
	if (grain === 'quarter') {
		const endYear = m > 10 ? y + 1 : y;
		return `${MONTHS[m - 1]}${DASH}${MONTHS[(m + 1) % 12]} ${endYear}`;
	}
	return m === 1 ? String(y) : `${y}${DASH}${String((y + 1) % 100).padStart(2, '0')}`;
}

/** Input is a fraction of $100: 0.385 is "$39", and anything that would round to nothing is "<$1". */
export function perHundred(v: Maybe<number>): string {
	if (!ok(v)) return NO_VALUE;
	const dollars = Math.round(v * 100);
	return dollars < 1 && v > 0 ? '<$1' : `$${dollars}`;
}

/** "2025-26" with a hyphen that does not break across lines. */
export const keepYears = (text: string) => text.replace(/(\d{4})-(\d\d)(?!\d|-)/g, '$1\u2011$2');

export const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
