import type { Level } from './types.ts';

/** Everything the site says about a government that is not in its data file. One entry adds its page and its menu link. */
export const LEVELS: Record<Level, { label: string; title: string; intro: string; bodies: string; body: string }> = {
	federal: {
		label: 'Federal',
		title: 'Government of Canada',
		intro: 'Federal spending by month, sector and department. The fiscal year runs April to March.',
		bodies: 'Departments',
		body: 'Department'
	},
	ontario: {
		label: 'Ontario',
		title: 'Ontario',
		intro: 'Provincial spending by quarter, sector and ministry. The fiscal year runs April to March.',
		bodies: 'Ministries',
		body: 'Ministry'
	},
	toronto: {
		label: 'Toronto',
		title: 'City of Toronto',
		intro: 'What the City spends and the budgets it approves, by year, sector and division. The fiscal year runs January to December.',
		bodies: 'City divisions',
		body: 'Service'
	}
};
export const LEVEL_KEYS = Object.keys(LEVELS) as Level[];

/** Governments that appear in some rows, in the usual order: filters offer only these. */
export const levelsIn = (rows: { level: Level }[] | undefined | null): Level[] =>
	LEVEL_KEYS.filter((level) => rows?.some((r) => r.level === level));

/** Rows of one government; undefined for all of them, so a list then shows its full total. */
export const filterRows = <R extends { level: Level }>(rows: R[] | undefined, level: Level | 'all'): R[] | undefined =>
	level === 'all' ? undefined : rows?.filter((r) => r.level === level);
