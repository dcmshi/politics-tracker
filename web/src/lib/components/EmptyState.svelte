<script lang="ts">
	let { kind }: { kind: 'missing' | 'empty' } = $props();
</script>

<div>
	{#if kind === 'missing'}
		<strong>Data not loaded yet</strong>
		<p>This section will fill in once its source has been downloaded and processed.</p>
	{:else}
		<strong>Nothing to show</strong>
		<p>The source loaded, but it has no figures for this view.</p>
	{/if}
</div>

<style>
	div {
		display: grid;
		place-content: center;
		text-align: center;
		gap: var(--s1);
		min-height: 12rem;
		padding: var(--s5);
		border: 1px dashed var(--axis);
		border-radius: var(--radius);
		color: var(--ink-2);
		font-size: var(--text-sm);
	}
	strong {
		color: var(--ink);
		font-size: var(--text-md);
	}
</style>
