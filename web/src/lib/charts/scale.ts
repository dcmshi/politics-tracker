import { nice, ticks } from 'd3-array';

/** A straight axis: where a value sits, in percent of the plot, and round tick values. */
export interface Scale {
	min: number;
	max: number;
	at: (v: number) => number;
	ticks: number[];
}

export function linear(min: number, max: number, count = 4): Scale {
	const [lo, hi] = min === max ? [min, min + 1] : nice(min, max, count);
	return { min: lo, max: hi, at: (v) => ((v - lo) / (hi - lo)) * 100, ticks: ticks(lo, hi, count) };
}

/** An axis from zero in fixed steps, for units with natural marks such as $25 of $100. */
export function stepped(step: number, max: number): Scale {
	const count = Math.ceil(max / step - 1e-9);
	return { min: 0, max: count * step, at: (v) => (v / (count * step)) * 100, ticks: Array.from({ length: count + 1 }, (_, i) => i * step) };
}
