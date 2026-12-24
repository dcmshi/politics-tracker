<!-- The cautions about one chart or table, printed with it. -->
<script lang="ts">
	import { usePage } from '#lib/data/page-context.ts';
	let { block }: { block: unknown } = $props();
	const page = usePage();
	const notes = $derived(page.notesAbout(block));
</script>

{#each notes as n (n.title)}
	<p><strong>{n.title}.</strong> {n.text}</p>
{/each}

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
