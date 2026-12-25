<!-- Headline numbers. A phone shows the first three as compact lines; the rest unfold. -->
<script lang="ts">
	import type { Stat } from '#lib/data/types.ts';
	import StatCard from './StatCard.svelte';
	let { stats }: { stats: Stat[] } = $props();
	const FIRST = 3;
	/** Cards to a row, so that no row ends in a hole: 5 are 3 and 2, or one row where there is room. */
	const n = $derived(stats.length);
	const medium = $derived(n === 4 ? 2 : Math.min(n, 3));
	const wide = $derived(n <= 5 ? n : Math.ceil(n / 2));
	let all = $state(false);
</script>

{#if stats.length}
	<div>
		<dl class={{ all }} style:--medium={medium} style:--wide={wide}>
			{#each stats as stat (stat.key)}<StatCard {stat} />{/each}
		</dl>
		{#if stats.length > FIRST}
			<button class="btn" aria-expanded={all} onclick={() => (all = !all)}>
				{all ? 'Fewer figures' : `${stats.length - FIRST} more ${stats.length - FIRST === 1 ? 'figure' : 'figures'}`}
			</button>
		{/if}
	</div>
{/if}

<style>
	dl {
		--per-row: var(--medium);
		display: flex;
		flex-wrap: wrap;
		gap: 1px;
		background: var(--rule);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		overflow: hidden;
	}
	dl > :global(*) {
		flex: 1 1 calc(100% / var(--per-row) - 1px);
		min-width: 0;
	}
	.btn {
		display: none;
		margin-top: var(--s2);
	}
	@media (min-width: 75rem) {
		dl {
			--per-row: var(--wide);
		}
	}
	@media (max-width: 40rem) {
		dl {
			--per-row: 1;
		}
		dl:not(.all) > :global(:nth-child(n + 4)) {
			display: none;
		}
		.btn {
			display: inline-block;
		}
	}
</style>
