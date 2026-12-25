<!--
	What a ranking of names cannot rank, because no name is published: amounts beside the bars, by the reason. Not bars,
	since one of them is often larger than any name's and would lead the ranking or shrink every bar in it.
-->
<script lang="ts">
	let { rows }: { rows: { label: string; text: string; note?: string | null }[] } = $props();
</script>

{#if rows.length}
	<div>
		<p>Not ranked, because no name is published:</p>
		<ul>
			{#each rows as r (r.label)}
				<li><span>{r.label}{#if r.note}{' '}<small>{r.note}</small>{/if}</span><strong>{r.text}</strong></li>
			{/each}
		</ul>
	</div>
{/if}

<style>
	div {
		border-top: 1px solid var(--rule);
		padding-top: var(--s3);
		font-size: var(--text-sm);
	}
	p {
		color: var(--ink-2);
	}
	ul {
		list-style: none;
		padding: 0;
		margin-top: var(--s2);
		display: grid;
		gap: var(--s1);
	}
	li {
		display: flex;
		justify-content: space-between;
		gap: var(--s4);
	}
	small {
		display: block;
		color: var(--ink-2);
	}
	strong {
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
</style>
