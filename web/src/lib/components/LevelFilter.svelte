<!--
	Filter by government. Offers only the governments present, and nothing when there is one.
	`all={false}` for figures that must not be mixed: one government is always chosen.
-->
<script lang="ts">
	import { LEVELS } from '#lib/data/levels.ts';
	import type { Level } from '#lib/data/types.ts';
	import Segmented from './Segmented.svelte';
	let { value = $bindable('all'), levels, all = true }: { value?: Level | 'all'; levels: Level[]; all?: boolean } = $props();
</script>

{#if levels.length > 1}
	<Segmented
		legend="Government"
		bind:value
		options={[...(all ? [{ value: 'all' as const, label: 'All governments' }] : []), ...levels.map((level) => ({ value: level, label: LEVELS[level].label }))]}
	/>
{/if}
