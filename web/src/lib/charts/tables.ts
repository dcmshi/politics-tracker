import type { Column } from '#lib/components/DataTable.svelte';
import type { Grain, Series, Unit } from '#lib/data/types.ts';
import * as fmt from '#lib/design/format.ts';

type Row = Record<string, string | number | null>;

/** Table view of any set of series: one row per period, newest first. */
export function seriesTable(series: Series[], grain: Grain, unit: Unit): { columns: Column<Row>[]; rows: Row[] } {
	const byDate = new Map<string, Row>();
	for (const s of series)
		for (const [d, v] of s.points) {
			const row = byDate.get(d) ?? { date: d, period: fmt.period(d, grain) };
			row[s.key] = v;
			byDate.set(d, row);
		}
	return {
		columns: [{ key: 'period', label: 'Period', sortKey: 'date' }, ...series.map((s) => ({ key: s.key, label: s.label, format: unit }))],
		rows: [...byDate.values()].sort((a, b) => (String(a.date) < String(b.date) ? 1 : -1))
	};
}
