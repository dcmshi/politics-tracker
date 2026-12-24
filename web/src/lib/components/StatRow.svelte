<script lang="ts">
	import type { Stat } from '#lib/data/types.ts';
	import StatCard from './StatCard.svelte';
	let { stats }: { stats: Stat[] } = $props();
</script>

{#if stats.length}
	<dl class={{ three: stats.length === 6 }}>
		{#each stats as stat (stat.key)}<StatCard {stat} />{/each}
	</dl>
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
	/* Six cards fill two rows of three instead of leaving a hole. */
	@media (min-width: 64rem) {
		.three {
			grid-template-columns: repeat(3, 1fr);
		}
	}
</style>
