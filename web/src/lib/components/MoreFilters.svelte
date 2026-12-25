<!-- Filters beside the main one. Always in view on a wide screen; behind one button on a phone, which says how many are set. -->
<script lang="ts">
	import type { Snippet } from 'svelte';
	let { active, children }: { active: number; children: Snippet } = $props();
	let open = $state(false);
	const id = $props.id();
</script>

<button class="btn" aria-expanded={open} aria-controls={id} onclick={() => (open = !open)}>{open ? 'Fewer filters' : `More filters${active ? ` (${active} set)` : ''}`}</button>
<div {id} class={{ open }}>{@render children()}</div>

<style>
	button {
		display: none;
	}
	div {
		display: contents;
	}
	@media (max-width: 40rem) {
		button {
			display: block;
		}
		div:not(.open) {
			display: none;
		}
	}
</style>
