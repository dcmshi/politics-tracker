<!-- How figures are counted, in one line: beside every number, chart and opening sentence that states dollars. -->
<script lang="ts">
	import { LEVELS } from '#lib/data/levels.ts';
	import type { Basis, Whole } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';

	interface Props {
		/** Repeats are printed once. Nothing is printed when there are none. */
		bases: (Basis | null)[];
		/** What shares are part of, or per-person figures are worked out from. */
		wholes?: Whole[];
	}
	let { bases, wholes = [] }: Props = $props();
	const labels = $derived([...new Set(bases.flatMap((b) => (b ? [b.label] : [])))]);
	const name = (w: Whole) => [...(w.level && wholes.length > 1 ? [LEVELS[w.level].label] : []), w.period_label].join(', ');
</script>

{#if labels.length}
	<span>Counted as {labels.join('; ')}.{#if wholes.length}{' '}Total: {wholes.map((w) => `${fmt.cadCompact(w.amount)} (${name(w)})`).join('; ')}.{/if}</span>
{/if}

<style>
	span {
		display: block;
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
</style>
