import type { EventMarker, Point, TimeSeriesData } from '#lib/data/types.ts';

/** Dates on which one line is cut because the way of counting changed. */
export const cutsFor = (key: string, events: EventMarker[]): string[] =>
	events.filter((e) => e.kind === 'break' && (!e.series_key || e.series_key === key)).map((e) => e.date);

/** A line's points as separate stretches, so nothing is drawn across a break. */
export function segments(points: Point[], cuts: string[]): Point[][] {
	const parts: Point[][] = [[]];
	points.forEach((p, i) => {
		if (i > 0 && cuts.some((c) => points[i - 1][0] < c && p[0] >= c)) parts.push([]);
		parts[parts.length - 1].push(p);
	});
	return parts;
}

/** Breaks and incomplete periods in words, for charts too small to label them. */
export function countingNotes(data: TimeSeriesData): string[] {
	return [
		...data.events.filter((e) => e.kind === 'break').map((e) => `Line cut in ${e.date.slice(0, 4)}: ${e.label.charAt(0).toLowerCase()}${e.label.slice(1)}.`),
		...(data.incomplete_before ? [`Records before ${data.incomplete_before.slice(0, 4)} are incomplete.`] : []),
		...(data.partial_after ? [`From ${data.partial_after.slice(0, 4)} the period is not finished.`] : [])
	];
}
