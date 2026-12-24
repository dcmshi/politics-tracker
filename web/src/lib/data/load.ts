import { assets } from '$app/manifest';
import { asset } from '$app/paths';
import type { FileDataMap, PageDataMap, PageName } from './types.ts';

export type LoadResult<T> = {
	/** Name of the page's data file, for links to it. */
	page: PageName;
} & (
	/** The exported file loaded. */
	| { status: 'live'; data: T; problem: null }
	/** No usable exported file; showing made-up sample figures. */
	| { status: 'sample'; data: T; problem: string | null }
	/** Neither file could be read. */
	| { status: 'missing'; data: null; problem: string }
);

// Files present at build time. Checking first avoids a 404 in the console for
// every page whose data has not been exported yet.
const available = new Set<string>(assets.map((a) => a.path));

async function read<T>(fetch: typeof globalThis.fetch, path: string): Promise<T | string> {
	if (!available.has(path)) return `${path} has not been exported`;
	try {
		const response = await fetch(asset(path as Parameters<typeof asset>[0]));
		if (!response.ok) return `${path} returned HTTP ${response.status}`;
		const json = await response.json();
		if (!json || typeof json !== 'object' || !json.meta) return `${path} has no "meta" block`;
		if (json.meta.schema_version !== 1) {
			return `${path} has schema_version ${json.meta.schema_version}; this site reads version 1`;
		}
		return json as T;
	} catch (e) {
		return `${path} could not be read (${e instanceof Error ? e.message : e})`;
	}
}

/**
 * Loads `data/<page>.json`, or the labelled sample when it is absent or broken.
 * Never throws, so one bad file cannot take a page down.
 */
export async function loadPage<P extends PageName>(
	fetch: typeof globalThis.fetch,
	page: P
): Promise<LoadResult<PageDataMap[P]>> {
	const real = await read<PageDataMap[P]>(fetch, `data/${page}.json`);
	if (typeof real !== 'string') {
		return real.meta.is_sample
			? { page, status: 'sample', data: real, problem: null }
			: { page, status: 'live', data: real, problem: null };
	}

	// "Not exported yet" is normal; anything else is a fault worth showing.
	const problem = available.has(`data/${page}.json`) ? real : null;
	const sample = await read<PageDataMap[P]>(fetch, `data/sample/${page}.json`);
	return typeof sample === 'string'
		? { page, status: 'missing', data: null, problem: problem ?? sample }
		: { page, status: 'sample', data: sample, problem };
}

const fetched = new Map<string, Promise<unknown>>();

/**
 * Fetches a file a page does not embed, once. Each * in the key takes the next name, such as a
 * government and a year. `sample` when the page itself shows sample figures; `fetch` inside a
 * +page.ts, which embeds the file in the page after all. Never throws: a string says what went wrong.
 */
export function loadFile<K extends keyof FileDataMap>(
	from: { sample: boolean; fetch?: typeof globalThis.fetch },
	key: K,
	...names: string[]
): Promise<FileDataMap[K] | string> {
	const path = `data/${from.sample ? 'sample/' : ''}${names.reduce<string>((p, name) => p.replace('*', name), key)}.json`;
	let file = fetched.get(path) as Promise<FileDataMap[K] | string> | undefined;
	if (!file) {
		file = read<FileDataMap[K]>(from.fetch ?? fetch, path);
		fetched.set(path, file);
		// A failed download may work the next time.
		void file.then((found) => typeof found === 'string' && fetched.delete(path));
	}
	return file;
}
