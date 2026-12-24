<!-- Says in words what the bands behind a line show: who governed, and when each term began. -->
<script lang="ts">
	import { inOffice, leaderName, standing } from '#lib/data/governments.ts';
	import type { Government } from '#lib/data/types.ts';
	let { terms }: { terms: Government[] } = $props();
</script>

{#if terms.length}
	<details>
		<summary>Shaded bands show who governed; dotted lines, a new term or leader</summary>
		<ul>
			{#each terms as g (g.start_date)}
				<li>
					{inOffice(g)}: <strong>{leaderName(g)}</strong>{#if g.party}, {g.party}{/if}{#if standing(g)}, {standing(g)}{/if}{#if g.note}. {g.note}{/if}
				</li>
			{/each}
		</ul>
	</details>
{/if}

<style>
	details {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
	summary {
		cursor: pointer;
	}
	strong {
		color: var(--ink);
		font-weight: 600;
	}
	ul {
		padding-left: 1.2rem;
		margin-top: var(--s1);
	}
</style>
