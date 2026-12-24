import type { Level, SectorComparison, SectorKey, Series, SourceRef, TimeSeriesData } from './types.ts';

/** Names as in core.sectors, in the same order. */
export const SECTOR_LABEL: Record<SectorKey, string> = {
	health: 'Health',
	education: 'Education',
	social_services_and_housing: 'Social services and housing',
	transportation_and_infrastructure: 'Transportation and infrastructure',
	public_safety_and_justice: 'Public safety and justice',
	defence: 'Defence',
	environment: 'Environment',
	economy_and_jobs: 'Economy and jobs',
	culture_and_recreation: 'Culture and recreation',
	general_government: 'General government',
	debt_charges: 'Debt charges',
	other: 'Other'
};

/** One government's sectors as one chart, taken from the sector-by-sector charts. */
export function sectorsOf(level: Level, comparisons: SectorComparison[], headline: string | null): TimeSeriesData | null {
	const found = comparisons.filter((c) => c.series.nominal.some((s) => s.key === level));
	if (!found.length) return null;
	const pick = (c: SectorComparison, series: Series[] | null): Series[] =>
		(series ?? []).filter((s) => s.key === level).map((s) => ({ ...s, key: c.sector, label: c.label }));
	const real = found.flatMap((c) => pick(c, c.series.real_per_capita));
	const sources = new Map<string, SourceRef>(found.flatMap((c) => c.series.sources).map((s) => [s.name, s]));
	return {
		...found[0].series,
		headline,
		nominal: found.flatMap((c) => pick(c, c.series.nominal)),
		real_per_capita: real.length ? real : null,
		events: found.flatMap((c) => c.series.events.filter((e) => !e.series_key || e.series_key === level).map((e) => ({ ...e, series_key: c.sector }))),
		sources: [...sources.values()]
	};
}
