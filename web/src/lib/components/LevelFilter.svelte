<script lang="ts">
	import type { Level } from '#lib/data/types.ts';
	import Segmented from './Segmented.svelte';
	let { value = $bindable('all') }: { value?: Level | 'all' } = $props();
</script>

<Segmented
	legend="Government"
	bind:value
	options={[
		{ value: 'all', label: 'All governments' },
		{ value: 'federal', label: 'Federal' },
		{ value: 'ontario', label: 'Ontario' },
		{ value: 'toronto', label: 'Toronto' }
	]}
/>
