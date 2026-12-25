// Pure sums over lines: what a chart works out from exported points, kept apart from drawing so it can be tested.
import type { Grain, Point } from '#lib/data/types.ts';
import { segments } from './breaks.ts';

/** Periods in a year, for the grains whose months or quarters hide the direction of a line. */
export const PER_YEAR: Partial<Record<Grain, number>> = { month: 12, quarter: 4 };

/**
 * The average of each period and those before it, `size` in all. Null until there are that many
 * in a row with a value, so nothing is averaged across a gap or a change in the way of counting.
 */
export function trailing(points: Point[], cuts: string[], size: number): Point[] {
	return segments(points, cuts).flatMap((part) =>
		part.map(([date], i): Point => {
			const run = part.slice(Math.max(0, i - size + 1), i + 1).map((p) => p[1]);
			return [date, run.length === size && run.every((v) => v !== null) ? run.reduce((a: number, v) => a + v!, 0) / size : null];
		})
	);
}

export interface Change {
	from: Point;
	to: Point;
	/** The line was cut less than `years` ago, so the change starts at the cut. */
	cut: boolean;
}

/**
 * The newest value and the one `years` before it, or the oldest since the last change in the way
 * of counting. The same rule as long_run() in export/headlines.py, so chart and headline agree.
 */
export function longRun(points: Point[], cuts: string[], years = 10): Change | null {
	const parts = segments(points, cuts).map((part) => part.filter((p) => p[1] !== null));
	const at = parts.findLastIndex((part) => part.length >= 3);
	if (at < 0) return null;
	const part = parts[at];
	const to = part[part.length - 1];
	const oldest = `${Number(to[0].slice(0, 4)) - years}${to[0].slice(4)}`;
	const from = part.find((p) => p[0] >= oldest)!;
	return from[1]! > 0 ? { from, to, cut: at > 0 && from[0] > oldest } : null;
}

const newest = (points: Point[]) => points.findLast((p) => p[1] !== null)?.[1] ?? null;
const middle = (values: number[]) => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)];

/**
 * Where to end the axis so that one or two extreme years do not flatten the rest, or null when
 * there are none. A line that has simply grown has none: its newest value is not back near the middle.
 */
export function usualTop(points: Point[], times = 3): number | null {
	const values = points.flatMap((p) => (p[1] === null ? [] : [p[1]]));
	const now = newest(points);
	if (values.length < 4 || now === null) return null;
	const limit = middle(values) * times;
	const usual = values.filter((v) => v <= limit);
	const extreme = values.length - usual.length;
	return limit > 0 && now <= limit && extreme > 0 && extreme <= Math.max(1, values.length * 0.15) ? Math.max(...usual) : null;
}

/** True when the largest line is so far above the smallest that one shared axis would draw the smallest flat. */
export function farApart(lines: Point[][], times = 10): boolean {
	const tops = lines.map((points) => Math.max(0, ...points.map((p) => p[1] ?? 0))).filter((v) => v > 0);
	return tops.length > 1 && Math.max(...tops) >= times * Math.min(...tops);
}

/** Up to `count` of the dates, evenly spaced, counted back from the newest so that it always has a mark. */
export function spaced(dates: string[], count: number): string[] {
	const step = Math.max(1, Math.ceil((dates.length - 1) / Math.max(count - 1, 1)));
	return dates.filter((_, i) => (dates.length - 1 - i) % step === 0);
}

/** Two dates that a reader takes for the same period. Federal years start in April and Toronto's in January, so yearly dates match by year. */
export const sameStop = (a: string, b: string, grain: Grain) => (grain === 'year' ? a.slice(0, 4) === b.slice(0, 4) : a === b);

/** One date for each period in any of the lines, oldest first: the places a reader can stop at. */
export function stopsOf(lines: Point[][], grain: Grain): string[] {
	const dates = [...new Set(lines.flatMap((points) => points.map((p) => p[0])))].sort();
	return dates.filter((d, i) => !dates[i + 1] || !sameStop(d, dates[i + 1], grain));
}

/** A line's point in a period, whichever day its own year starts on. */
export const pointAt = (points: Point[], stop: string, grain: Grain): Point | undefined => points.find((p) => sameStop(p[0], stop, grain));
