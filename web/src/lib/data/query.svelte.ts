import { onMount } from 'svelte';
import { goto } from '$app/navigation';
import { page } from '$app/state';

/**
 * What a reader has chosen on a page, kept in the address after "?", so a view can be shared
 * and the back button works. Create it while a component starts: `const query = new Query()`.
 *
 * The pages are built ahead of time, where there is no query. So every value is null until the
 * page is running, and a page must have a default for each.
 */
export class Query {
	#live = $state(false);
	constructor() {
		onMount(() => {
			this.#live = true;
		});
	}
	/** True once the address can be read. */
	get live() {
		return this.#live;
	}
	get(name: string): string | null {
		return this.#live ? page.url.searchParams.get(name) : null;
	}
	/** The address with some values changed; null or '' takes one out. For ordinary links, with data-sveltekit-reset={false} to stay in place. */
	href(changes: Record<string, string | null | undefined>): string {
		const next = new URLSearchParams(this.#live ? page.url.search : '');
		for (const [name, value] of Object.entries(changes)) {
			if (value) next.set(name, value);
			else next.delete(name);
		}
		const text = next.toString();
		return page.url.pathname + (text ? `?${text}` : '');
	}
	/** Changes the address from a control, leaving scroll and focus alone. */
	set(changes: Record<string, string | null | undefined>) {
		void goto(this.href(changes), { reset: false });
	}
}

/** The address of a page with something chosen on it. `path` comes from resolve(). */
export const withQuery = (path: string, values: Record<string, string | null | undefined>): string => {
	const query = new URLSearchParams(Object.entries(values).flatMap(([name, value]) => (value ? [[name, value]] : [])));
	return `${path}?${query}`;
};
