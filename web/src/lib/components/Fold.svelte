<!--
	Something long behind one line that says what it is. Nothing in it is drawn or fetched before it is
	opened. `Browse` folds lists of records with it; charts that only add detail to a section go in one directly.
-->
<script lang="ts">
	import type { Snippet } from 'svelte';
	interface Props {
		title: string;
		/** What is inside, in a few words, beside the title. */
		hint: string;
		/** charts: drawn when opened. records: rows that came with the page. file: rows fetched when opened. The smoke test goes by it. */
		kind?: 'charts' | 'records' | 'file';
		children: Snippet;
	}
	let { title, hint, kind = 'charts', children }: Props = $props();
	let open = $state(false);
</script>

<details bind:open data-fold={kind} class={{ stack: kind === 'charts' }}>
	<summary>
		<strong>{title}</strong>
		<span>{hint}</span>
	</summary>
	{#if open}{@render children()}{/if}
</details>

<style>
	details {
		background: var(--surface);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		min-width: 0;
	}
	summary {
		cursor: pointer;
		padding: var(--s3) var(--s4);
	}
	summary:hover strong {
		text-decoration: underline;
	}
	summary span {
		color: var(--ink-2);
		font-size: var(--text-sm);
		margin-left: var(--s2);
	}
	details > :global(:not(summary)) {
		margin: 0 var(--s4) var(--s4);
	}
	/* Charts keep the width and the frames they have outside. */
	.stack[open] {
		background: none;
		border-color: transparent;
	}
	.stack[open] > summary {
		padding-inline: 0;
	}
	.stack > :global(:not(summary)) {
		margin: 0 0 var(--s5);
	}
	.stack > :global(:last-child) {
		margin-bottom: 0;
	}
</style>
