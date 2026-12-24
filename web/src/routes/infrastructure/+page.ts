import { loadPage } from '#lib/data/load.ts';

export const load = async ({ fetch }) => ({ result: await loadPage(fetch, 'infrastructure') });
