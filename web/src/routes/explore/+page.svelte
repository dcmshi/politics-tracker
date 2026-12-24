<script lang="ts">
	import Explorer from '#lib/components/Explorer.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	let { data } = $props();
</script>

<PageShell
	title="Explore the spending"
	intro="Go from a whole government to a sector, an organization, a program and what it was spent on, for any year. Then see the year’s contracts, grants and payments."
	result={data.result}
>
	{#snippet lead(d)}<Explorer levels={d.levels} first={data.first} />{/snippet}
	{#snippet children()}{/snippet}
</PageShell>
