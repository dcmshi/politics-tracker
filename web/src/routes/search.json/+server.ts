import { LEVELS, LEVEL_KEYS } from '#lib/data/levels.ts';
import { loadFile, loadPage } from '#lib/data/load.ts';
import type { SearchEntry, SearchIndex } from '#lib/data/search.ts';

/** Written to a file when the site is built, from the same data files as the pages, so it cannot name what they do not hold. */
export const prerender = true;

/** Money no program is named for: not something to look up. */
const REST = 'not-broken-down';
const query = (values: Record<string, string | null | undefined>) =>
	new URLSearchParams(Object.entries(values).flatMap(([name, value]) => (value ? [[name, value]] : []))).toString();

export async function GET({ fetch }) {
	const entries: SearchEntry[] = [];

	const explore = await loadPage(fetch, 'explore');
	const from = { sample: explore.status === 'sample', fetch };
	for (const { level, last_year } of explore.data?.levels ?? []) {
		const label = LEVELS[level].label;
		const [index, year] = await Promise.all([loadFile(from, 'explore/*/index', level), loadFile(from, 'explore/*/years/*', level, last_year)]);
		if (typeof year !== 'string') for (const s of year.sectors) entries.push(['sector', s.name, label, query({ gov: level, sector: s.id })]);
		if (typeof index === 'string') continue;
		for (const o of index.organizations ?? []) {
			const year = o.last_year === last_year ? null : o.last_year;
			entries.push(['organization', o.name, year ? `${label}, to ${year}` : label, query({ gov: level, year, org: o.id }), o.former_names.join(' ') || undefined]);
			const org = await loadFile(from, 'explore/*/organizations/*', level, o.id);
			if (typeof org === 'string') continue;
			/** Each program once, as it was named in its newest year. */
			const seen = new Set<string>([REST]);
			for (const y of org.years.toReversed())
				for (const p of y.programs) {
					if (seen.has(p.id)) continue;
					seen.add(p.id);
					const old = y.fiscal_year === last_year ? null : y.fiscal_year;
					entries.push(['program', p.name, `${o.name}, ${label}${old ? `, to ${old}` : ''}`, query({ gov: level, year: old, org: o.id, program: p.id })]);
				}
		}
	}

	const votes = await loadPage(fetch, 'votes');
	const listed = new Set(votes.data?.levels?.map((l) => l.level));
	for (const level of LEVEL_KEYS.filter((l) => listed.has(l))) {
		const file = await loadFile({ sample: votes.status === 'sample', fetch }, 'votes/*', level);
		if (typeof file === 'string') continue;
		for (const m of file.members)
			entries.push(['member', m.name, [m.parties.at(-1), m.districts.at(-1), LEVELS[level].label].filter(Boolean).join(', '), query({ gov: level, member: m.name })]);
	}

	const ridings = await loadPage(fetch, 'ridings');
	for (const r of ridings.data?.ridings ?? []) if (r.years.length) entries.push(['riding', r.name, r.province ?? '', query({ riding: r.id })]);

	return new Response(JSON.stringify({ entries } satisfies SearchIndex), { headers: { 'content-type': 'application/json' } });
}
