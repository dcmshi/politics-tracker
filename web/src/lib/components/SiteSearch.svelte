<!--
	Search over everything with a page or a view of its own: pages, sectors, organizations,
	programs, elected members and ridings. One dialog for the whole site, opened through
	`searchBox`, with "/" or with Ctrl+K. Its list is fetched the first time it opens.
-->
<script lang="ts">
	import { tick, untrack } from 'svelte';
	import { afterNavigate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { plain, score, SEARCH_KINDS, type SearchEntry, type SearchIndex, type SearchKind } from '#lib/data/search.ts';
	import { PAGES } from '#lib/nav.ts';
	import { searchBox } from '#lib/search.svelte.ts';

	/** Results shown of each kind. */
	const SHOWN = 6;

	interface Item {
		name: string;
		note: string;
		href: string;
		group: string;
		/** No longer in the newest year, so its link names an older one. */
		past: boolean;
		plain: string;
		also: string;
	}
	const pages: Item[] = PAGES.map((p) => ({ name: p.label, note: p.about, href: p.href, group: 'Pages', past: false, plain: plain(p.label), also: plain(`${p.about} ${p.ask ?? ''}`) }));
	const item = ([kind, name, note, query, also]: SearchEntry): Item => {
		const { label, path, hash } = SEARCH_KINDS[kind];
		return { name, note, href: `${resolve(path)}?${query}${hash}`, group: label, past: new URLSearchParams(query).has('year'), plain: plain(name), also: plain(`${note} ${also ?? ''}`) };
	};
	const GROUPS = ['Pages', ...(Object.keys(SEARCH_KINDS) as SearchKind[]).map((k) => SEARCH_KINDS[k].label as string)];

	let dialog = $state.raw<HTMLDialogElement>();
	let input = $state.raw<HTMLInputElement>();
	let results = $state.raw<HTMLElement>();
	let text = $state('');
	let items = $state.raw<Item[] | null>(null);
	let problem = $state(false);

	async function load() {
		if (items) return;
		problem = false;
		try {
			const response = await fetch(resolve('/search.json'));
			if (!response.ok) throw new Error(`HTTP ${response.status}`);
			items = ((await response.json()) as SearchIndex).entries.map(item);
		} catch {
			problem = true;
		}
	}
	$effect(() => {
		if (searchBox.asked === null) return void dialog?.close();
		text = searchBox.asked;
		if (!dialog?.open) dialog?.showModal();
		// Untracked: the list arriving must not start the search over.
		untrack(() => void load());
		void tick().then(() => input?.select());
	});
	afterNavigate(() => searchBox.close());

	const query = $derived(plain(text));
	const groups = $derived.by(() => {
		if (!query) return [];
		const found = [...pages, ...(items ?? [])].flatMap((i) => {
			const s = score(query, i.plain, i.also);
			return s === null ? [] : [{ i, s }];
		});
		found.sort((a, b) => a.s - b.s || Number(a.i.past) - Number(b.i.past) || a.i.name.length - b.i.name.length);
		return GROUPS.flatMap((label) => {
			const own = found.filter((f) => f.i.group === label);
			return own.length ? [{ label, best: own[0].s, total: own.length, items: own.slice(0, SHOWN).map((f) => f.i) }] : [];
		}).sort((a, b) => a.best - b.best);
	});
	const total = $derived(groups.reduce((n, g) => n + g.total, 0));

	function onkeydown(e: KeyboardEvent) {
		if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
		e.preventDefault();
		const links = [...(results?.querySelectorAll('a') ?? [])];
		const at = links.indexOf(document.activeElement as HTMLAnchorElement) + (e.key === 'ArrowDown' ? 1 : -1);
		if (at < 0) input?.focus();
		else links[Math.min(at, links.length - 1)]?.focus();
	}
	function shortcut(e: KeyboardEvent) {
		const typing = (e.target as HTMLElement).closest?.('input, select, textarea, [contenteditable]');
		if ((e.key === '/' && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) || (e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey))) {
			e.preventDefault();
			searchBox.open();
		}
	}
</script>

<svelte:window onkeydown={shortcut} />

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions (a click outside closes it; Escape does the same) -->
<dialog bind:this={dialog} aria-label="Search this site" onclose={() => searchBox.close()} onclick={(e) => e.target === dialog && searchBox.close()} {onkeydown}>
	<form
		role="search"
		onsubmit={(e) => {
			e.preventDefault();
			results?.querySelector('a')?.click();
		}}
	>
		<input bind:this={input} bind:value={text} type="search" aria-label="Department, program, member or riding" placeholder="Department, program, member or riding" autocomplete="off" spellcheck="false" enterkeyhint="search" />
		<button type="button" class="btn" onclick={() => searchBox.close()}>Close</button>
	</form>
	<p class="visually-hidden" role="status">{query && items ? `${total.toLocaleString('en-CA')} ${total === 1 ? 'result' : 'results'}` : ''}</p>
	<div class="results" bind:this={results}>
		{#if problem}
			<p role="alert">The list of names did not load, so only pages are searched. <button class="btn" onclick={load}>Try again</button></p>
		{:else if query && !items}
			<p role="status">Loading the list of names…</p>
		{/if}
		{#each groups as g (g.label)}
			<section>
				<h2>{g.label}</h2>
				<ul>
					{#each g.items as i (i.href)}
						<li><a href={i.href} onclick={() => searchBox.close()}><strong>{i.name}</strong><span>{i.note}</span></a></li>
					{/each}
				</ul>
				{#if g.total > g.items.length}<p>{(g.total - g.items.length).toLocaleString('en-CA')} more. Add a word to narrow them down.</p>{/if}
			</section>
		{:else}
			{#if query && items}
				<p>Nothing is named “{text}”. Suppliers and grant recipients are not searched here: look in the lists at the end of <a href={resolve('/contracts')}>Contracts and grants</a>.</p>
			{:else if !query}
				<p>Names are searched as published, with or without accents. Former names of departments work too.</p>
			{/if}
		{/each}
	</div>
</dialog>

<style>
	dialog {
		width: min(42rem, 100% - 2rem);
		max-height: min(40rem, 100dvh - 2rem);
		margin: max(1rem, 10vh) auto auto;
		padding: 0;
		border: 1px solid var(--axis);
		border-radius: var(--radius);
		background: var(--surface);
		color: var(--ink);
	}
	dialog[open] {
		display: flex;
		flex-direction: column;
	}
	dialog::backdrop {
		background: rgb(0 0 0 / 0.45);
	}
	form {
		display: flex;
		gap: var(--s2);
		padding: var(--s3);
		border-bottom: 1px solid var(--rule);
	}
	input {
		flex: 1;
		min-width: 0;
		font-size: var(--text-md);
	}
	.results {
		overflow-y: auto;
		padding: var(--s3);
		display: grid;
		gap: var(--s3);
	}
	h2 {
		font-size: var(--text-xs);
		font-weight: 550;
		letter-spacing: 0;
		color: var(--ink-2);
		padding: 0 var(--s2);
	}
	ul {
		list-style: none;
		padding: 0;
	}
	li a {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		align-content: center;
		column-gap: var(--s3);
		min-height: var(--tap);
		padding: var(--s1) var(--s2);
		border-radius: var(--radius);
		text-decoration: none;
		line-height: 1.35;
	}
	li a:hover,
	li a:focus-visible {
		background: var(--surface-2);
	}
	li a:focus-visible {
		outline-offset: -2px;
	}
	strong {
		font-size: var(--text-sm);
		font-weight: 600;
	}
	span,
	p {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
	p {
		padding: 0 var(--s2);
	}
	@media (max-width: 40rem) {
		dialog {
			width: calc(100% - 1rem);
			max-width: none;
			max-height: calc(100dvh - 1rem);
			margin-top: 0.5rem;
		}
		li span {
			flex-basis: 100%;
		}
	}
</style>
