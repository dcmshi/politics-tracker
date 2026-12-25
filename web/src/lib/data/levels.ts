import type { Level } from './types.ts';

/** Everything the site says about a government that is not in its data files. One entry adds its two pages and their menu links. */
export const LEVELS: Record<Level, { label: string; title: string; intro: string; bodies: string; body: string; finances: { title: string; intro: string } }> = {
	federal: {
		label: 'Federal',
		title: 'Government of Canada',
		intro: 'Federal spending by month, sector and department. The fiscal year runs April to March.',
		bodies: 'Departments',
		body: 'Department',
		finances: { title: 'Federal finances', intro: 'What the federal government takes in, owes and owns: revenue, debt and interest, taxes not collected, tax measures and Crown corporations.' }
	},
	ontario: {
		label: 'Ontario',
		title: 'Ontario',
		intro: 'Provincial spending by quarter, sector and ministry. The fiscal year runs April to March.',
		bodies: 'Ministries',
		body: 'Ministry',
		finances: { title: 'Ontario’s finances', intro: 'What the Province takes in, owes and pays its people: revenue, debt and interest, money asked for during the year, and public salaries.' }
	},
	toronto: {
		label: 'Toronto',
		title: 'City of Toronto',
		intro: 'What the City spends and the budgets it approves, by year, sector and division. The fiscal year runs January to December.',
		bodies: 'City divisions',
		body: 'Service',
		finances: { title: 'Toronto’s finances', intro: 'What the City takes in, owes and owns: revenue, property tax, debt, reserves, companies and staff.' }
	}
};
export const LEVEL_KEYS = Object.keys(LEVELS) as Level[];

/** Governments that appear in some rows, in the usual order: filters offer only these. */
export const levelsIn = (rows: { level: Level }[] | undefined | null): Level[] =>
	LEVEL_KEYS.filter((level) => rows?.some((r) => r.level === level));

/** Rows of one government; undefined for all of them, so a list then shows its full total. */
export const filterRows = <R extends { level: Level }>(rows: R[] | undefined, level: Level | 'all'): R[] | undefined =>
	level === 'all' ? undefined : rows?.filter((r) => r.level === level);
