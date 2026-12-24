<!-- Headline numbers. A phone shows the first three as compact lines; the rest unfold. -->
<script lang="ts">
	import type { Stat } from '#lib/data/types.ts';
	import StatCard from './StatCard.svelte';
	let { stats }: { stats: Stat[] } = $props();
	const FIRST = 3;
	let all = $state(false);
</script>

{#if stats.length}
	<div>
		<dl class={{ three: stats.length === 6, all }}>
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
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(13.5rem, 1fr));
		gap: 1px;
		background: var(--rule);
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		overflow: hidden;
	}
	.btn {
		display: none;
		margin-top: var(--s2);
	}
	/* Six cards fill two rows of three instead of leaving a hole. */
	@media (min-width: 64rem) {
		.three {
			grid-template-columns: repeat(3, 1fr);
		}
	}
	@media (max-width: 40rem) {
		dl {
			grid-template-columns: minmax(0, 1fr);
		}
		dl:not(.all) > :global(:nth-child(n + 4)) {
			display: none;
		}
		.btn {
			display: inline-block;
		}
	}
</style>
