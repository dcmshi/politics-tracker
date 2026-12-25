<!--
	Where the figures above come from: each source with its dates and its way of counting. What it
	leaves out, and what that way of counting takes in, are one press away.
-->
<script lang="ts">
	import type { SourceRef } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { sources }: { sources: SourceRef[] } = $props();
	// Source links come from data files; only follow ordinary web addresses.
	const safe = (url: string) => /^https?:\/\//.test(url);
	const more = $derived(sources.filter((s) => s.caveat || s.basis));
</script>

<footer>
	<strong>{sources.length === 1 ? 'Source' : 'Sources'}</strong>
	{#each sources as s, i (i)}
		<p>
			{#if safe(s.url)}<a href={s.url} rel="external noopener">{s.name}</a>{:else}{s.name}{/if}{#if s.covers}, covers {s.covers}{/if}{#if s.as_of}, data as of {fmt.date(s.as_of)}{/if}.
			{#if s.basis}Counted as {s.basis.label}.{/if}
		</p>
	{/each}
	{#if more.length}
		<details>
			<summary>Limits and how it is counted</summary>
			{#each more as s, i (i)}
				<p>
					{#if sources.length > 1}<strong>{s.name}.</strong>{/if}
					{#if s.caveat}{s.caveat}{/if}
					{#if s.basis}<em>Counted as {s.basis.label}.</em> {s.basis.definition}{/if}
				</p>
			{/each}
		</details>
	{/if}
</footer>

<style>
	footer {
		margin-top: auto;
		border-top: 1px solid var(--rule);
		padding-top: var(--s3);
		font-size: var(--text-xs);
		color: var(--ink-2);
		line-height: 1.5;
	}
	strong {
		color: var(--ink);
		font-weight: 600;
	}
	p {
		max-width: 80ch;
	}
	summary {
		cursor: pointer;
	}
	summary:hover {
		color: var(--ink);
	}
	details p {
		margin-top: var(--s1);
	}
	em {
		font-style: normal;
		font-weight: 550;
	}
</style>
