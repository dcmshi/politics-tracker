import * as fmt from '#lib/design/format.ts';
import type { Government, GovernmentsData, IsoDate, Level } from './types.ts';

/** One leader's unbroken time in office, over as many terms as it lasted. */
export interface Stint {
	/** Short enough to print on a chart, e.g. "Harper (Conservative)". */
	name: string;
	start: IsoDate;
	end: IsoDate | null;
	/** The terms inside it, oldest first. */
	terms: Government[];
}

const surname = (leader: string) => leader.split(' ').at(-1)!;
export const leaderName = (g: Government) => g.leader ?? `${g.leader_title}’s office vacant`;

/** "minority", "majority", or nothing where parties do not sit. */
export const standing = (g: Government) => (g.is_majority === null ? '' : g.is_majority ? 'majority' : 'minority');

/** Terms of the same leader in a row, joined: the bands behind a chart. */
export function stints(terms: Government[]): Stint[] {
	const list: Stint[] = [];
	for (const g of terms) {
		const last = list.at(-1);
		if (last && last.terms[0].leader === g.leader && last.terms[0].party === g.party) {
			last.terms.push(g);
			last.end = g.end_date;
		} else {
			const name = g.leader ? surname(g.leader) : 'Vacant';
			list.push({ name: g.party ? `${name} (${g.party})` : name, start: g.start_date, end: g.end_date, terms: [g] });
		}
	}
	return list;
}

/** "Nov 4, 2015 to Mar 13, 2025". */
export const inOffice = (g: { start_date: IsoDate; end_date: IsoDate | null }) =>
	`${fmt.date(g.start_date)} to ${g.end_date ? fmt.date(g.end_date) : 'now'}`;

/** The terms that touch a span of dates. */
export const termsIn = (data: GovernmentsData | null, level: Level, from: IsoDate, to: IsoDate): Government[] =>
	(data?.levels.find((l) => l.level === level)?.bands ?? []).filter((g) => g.start_date <= to && (!g.end_date || g.end_date >= from));
