import type { Citation, EventMarker, Point, TimeSeriesData } from '#lib/data/types.ts';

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

/** Name of the one line whose older records are incomplete. Nothing when it is every line, or none. */
export function incompleteLine(block: unknown): string | undefined {
	const { nominal = [], incomplete_series: key } = (block ?? {}) as Partial<TimeSeriesData>;
	return nominal.find((s) => s.key === key)?.label;
}

/** Breaks and unusual periods of a block in words, each with the page it rests on. Every chart prints them; one without any gives []. */
export function countingNotes(block: unknown): { text: string; source?: Citation }[] {
	const { events = [], incomplete_before: before, partial_after: after, partial_label: label } = (block ?? {}) as Partial<TimeSeriesData>;
	const whose = incompleteLine(block);
	const year = (date: string) => date.slice(0, 4);
	return [
		// Several lines can be cut by one change.
		...new Map(events.filter((e) => e.kind === 'break').map((e) => [e.text, { text: e.text, source: e.source }])).values(),
		...(before ? [{ text: `${whose ? `${whose} records` : 'Records'} before ${year(before)} are incomplete.` }] : []),
		...(after && label ? [{ text: `${label} from ${year(after)}.` }] : [])
	];
}
