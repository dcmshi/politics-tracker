// When a vote was held, in words. The City publishes most of its older votes without a date: then only
// the meeting is known, or only which meeting it probably was, and the words say so.
import * as fmt from '#lib/design/format.ts';
import type { IsoDate } from './types.ts';

interface Held {
	date: IsoDate | null;
	date_to?: IsoDate;
	likely_date?: IsoDate;
	likely_date_to?: IsoDate;
}

const span = (from: IsoDate, to?: IsoDate) => (to ? `${fmt.date(from)} to ${fmt.date(to)}` : fmt.date(from));

/** "Mar 28, 2017", "Meeting of Mar 28, 2017 to Mar 30, 2017" or "Likely Mar 28, 2017". Null when nothing is known. */
export function voteDay(v: Held): string | null {
	if (v.date) return v.date_to ? `Meeting of ${span(v.date, v.date_to)}` : fmt.date(v.date);
	return v.likely_date ? `Likely ${span(v.likely_date, v.likely_date_to)}` : null;
}

/** What to sort such votes by. */
export const voteOrder = (v: Held): IsoDate | null => v.date ?? v.likely_date ?? null;
