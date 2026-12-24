<!-- Filter by government. Offers only the governments present, and nothing when there is one. -->
<script lang="ts">
	import { LEVELS } from '#lib/data/levels.ts';
	import type { Level } from '#lib/data/types.ts';
	import Segmented from './Segmented.svelte';
	let { value = $bindable('all'), levels }: { value?: Level | 'all'; levels: Level[] } = $props();
</script>

{#if levels.length > 1}
	<Segmented
		legend="Government"
		bind:value
		options={[{ value: 'all', label: 'All governments' }, ...levels.map((level) => ({ value: level, label: LEVELS[level].label }))]}
	/>
{/if}
