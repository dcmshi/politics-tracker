<!-- The same page for programs: its data file and its Markdown summary, as links in the page and in its head. -->
<script lang="ts">
	import { asset, resolve } from '$app/paths';
	import type { PageName } from '#lib/data/types.ts';
	import { slug } from '#lib/data/csv.ts';
	import { USE_THE_DATA } from '#lib/config.ts';

	let { page }: { page: PageName } = $props();
	/** Files the export writes beside each other: see export/access.py. */
	const file = (path: string) => asset(path as Parameters<typeof asset>[0]);
	const json = $derived(file(`/data/${page}.json`));
	const markdown = $derived(file(`/summaries/${page}.md`));
</script>

<svelte:head>
	<link rel="alternate" type="text/markdown" href={markdown} title="Summary of this page" />
	<link rel="alternate" type="application/json" href={json} title="Data for this page" />
</svelte:head>

<p>
	Data for this page: <a href={json} rel="external">JSON</a> · <a href={markdown} rel="external">summary in Markdown</a> ·
	<a href="{resolve('/about')}#{slug(USE_THE_DATA)}">how to use them</a>
</p>

<style>
	p {
		font-size: var(--text-sm);
		color: var(--ink-2);
	}
</style>
