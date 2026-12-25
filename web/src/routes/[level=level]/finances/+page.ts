import { LEVEL_KEYS } from '#lib/data/levels.ts';
import { loadPage } from '#lib/data/load.ts';

export const entries = () => LEVEL_KEYS.map((level) => ({ level }));
export const load = async ({ fetch, params }) => ({ level: params.level, result: await loadPage(fetch, `${params.level}_finances`) });
