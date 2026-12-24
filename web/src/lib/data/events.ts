import type { EventMarker, Level } from './types.ts';

const election = (date: string, label = 'Election'): EventMarker => ({ date, label, kind: 'election' });

/**
 * General election days (for Toronto, also the 2023 mayoral by-election).
 * Checked 2026-12-23 against:
 * - federal: House of Commons Procedure and Practice, 4th ed., Appendix 12
 *   https://www.ourcommons.ca/procedure/procedure-and-practice-4/app12-e.html
 * - Ontario: Elections Ontario, important dates (2018 on) and the 2014 post-event report (2011, 2014)
 *   https://www.elections.on.ca/political-entities-in-ontario/important-dates-for-the-elections
 * - Toronto: the City Clerk's declarations of results
 *   https://www.toronto.ca/city-government/elections/election-results-reports/election-results/
 */
export const ELECTIONS: Record<Level, EventMarker[]> = {
	federal: [
		election('2011-05-02'),
		election('2015-10-19'),
		election('2019-10-21'),
		election('2021-09-20'),
		election('2025-04-28')
	],
	ontario: [
		election('2011-10-06'),
		election('2014-06-12'),
		election('2018-06-07'),
		election('2022-06-02'),
		election('2025-02-27')
	],
	toronto: [
		election('2010-10-25'),
		election('2014-10-27'),
		election('2018-10-22'),
		election('2022-10-24'),
		election('2023-06-26', 'Mayoral by-election'),
		election('2026-10-26')
	]
};
