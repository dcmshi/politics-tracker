<!--
	A government's flag, as an addition to its colour, which stays the key to the charts.
	Shows nothing for a government without an entry in design/flags.ts.
	Keep it apart from a government's full name: side by side they would read as an official
	signature. Put it at the far end of the line, or beside the short label.
-->
<script lang="ts">
	import type { Level } from '#lib/data/types.ts';
	import { FLAGS } from '#lib/design/flags.ts';
	interface Props {
		level: Level;
		height?: string;
		/** For a flag that only repeats the words beside it, as in every row of a table. */
		decorative?: boolean;
	}
	let { level, height = '1em', decorative = false }: Props = $props();
	const flag = $derived(FLAGS[level]);
</script>

{#if flag}<img src={flag.src} alt={decorative ? '' : flag.name} width="200" height="100" style:height />{/if}

<style>
	img {
		display: inline-block;
		flex: none;
		width: auto;
		aspect-ratio: 2;
		/* Keeps white parts visible on a light page, and dark ones on a dark page. */
		outline: 1px solid var(--axis);
	}
</style>
