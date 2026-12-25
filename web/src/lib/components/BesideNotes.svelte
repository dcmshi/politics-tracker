<!-- What a reader needs to know about one chart or table, printed with it: cautions, changes in what is counted, and why other figures differ. -->
<script lang="ts">
	import { usePage } from '#lib/data/page-context.ts';
	import { countingNotes } from '#lib/charts/breaks.ts';
	import type { Difference } from '#lib/data/types.ts';
	import Cited from './Cited.svelte';
	import WhyDiffer from './WhyDiffer.svelte';

	/** `differences` replaces what the page says about the block, for one made from fetched files. */
	let { block, differences }: { block: unknown; differences?: Difference[] } = $props();
	const page = usePage();
	const notes = $derived(page.notesAbout(block));
	const counting = $derived(countingNotes(block));
</script>

{#each notes as n (n.title)}
	<p><strong>{n.title}.</strong> <Cited text={n.text} source={n.source} /></p>
{/each}
{#each counting as n (n.text)}<p><Cited {...n} /></p>{/each}
<WhyDiffer differences={differences ?? page.differencesAbout(block)} />

<style>
	p {
		border-left: 3px solid var(--notice-edge);
		padding-left: var(--s3);
		font-size: var(--text-xs);
		color: var(--ink-2);
		max-width: 80ch;
	}
	strong {
		color: var(--ink);
	}
</style>
