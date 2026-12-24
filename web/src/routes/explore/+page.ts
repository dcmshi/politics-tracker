import { loadFile, loadPage } from '#lib/data/load.ts';

/** The page, and the first view with it: the newest year of the first government. */
export const load = async ({ fetch }) => {
	const result = await loadPage(fetch, 'explore');
	const start = result.data?.levels?.[0];
	if (!start) return { result, first: null };
	const from = { sample: result.status === 'sample', fetch };
	const [index, year] = await Promise.all([
		loadFile(from, 'explore/*/index', start.level),
		loadFile(from, 'explore/*/years/*', start.level, start.last_year)
	]);
	return { result, first: typeof index === 'string' || typeof year === 'string' ? null : { index, year } };
};
