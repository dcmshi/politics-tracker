<script lang="ts">
	import type { SourceRef } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { sources }: { sources: SourceRef[] } = $props();
	// Source links come from data files; only follow ordinary web addresses.
	const safe = (url: string) => /^https?:\/\//.test(url);
</script>

<footer>
	<strong>Source and method</strong>
	{#each sources as s, i (i)}
		<p>
			{#if safe(s.url)}<a href={s.url} rel="external noopener">{s.name}</a>{:else}{s.name}{/if}{#if s.covers}, covers {s.covers}{/if}{#if s.as_of}, data as of {fmt.date(s.as_of)}{/if}.
			{#if s.caveat}{s.caveat}{/if}
			{#if s.basis}<em>Counted as {s.basis.label}.</em> {s.basis.definition}{/if}
		</p>
	{/each}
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
	em {
		font-style: normal;
		font-weight: 550;
	}
</style>
