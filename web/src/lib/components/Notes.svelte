<!-- One folded line at the top of a page: its general cautions and its date. Cautions about one chart sit beside that chart. -->
<script lang="ts">
	import type { DataNote } from '#lib/data/types.ts';
	import Cited from './Cited.svelte';

	interface Props {
		notes: DataNote[];
		/** e.g. "Updated Dec 24, 2026". */
		updated: string | null;
	}
	let { notes, updated }: Props = $props();
</script>

{#if notes.length}
<details>
	<summary>Read this first{#if updated}<span>{updated}</span>{/if}</summary>
	{#each notes as n (n.title)}<p><strong>{n.title}.</strong> <Cited text={n.text} source={n.source} /></p>{/each}
</details>
{:else if updated}
<p>{updated}</p>
{/if}

<style>
	details {
		border-left: 3px solid var(--notice-edge);
		padding: var(--s1) 0 var(--s1) var(--s4);
		font-size: var(--text-sm);
	}
	summary {
		cursor: pointer;
		font-weight: 650;
	}
	summary span {
		font-weight: 400;
		margin-left: var(--s3);
		color: var(--ink-2);
	}
	p {
		max-width: 85ch;
		color: var(--ink-2);
		margin-top: var(--s2);
	}
	strong {
		color: var(--ink);
	}
</style>
