<!--
	A table wider than the screen: scrolls sideways, by keyboard too, and shades the edge that
	hides more. `tall` also keeps the headings in view, on screens with room for it.
-->
<script lang="ts">
	import type { Snippet } from 'svelte';
	let { label, tall = false, children }: { label: string; tall?: boolean; children: Snippet } = $props();
	let area = $state.raw<HTMLElement>();
	let left = $state(false);
	let right = $state(false);

	function measure() {
		if (!area) return;
		left = area.scrollLeft > 1;
		right = area.scrollLeft + area.clientWidth < area.scrollWidth - 1;
	}
	$effect(() => {
		if (!area) return;
		const watch = new ResizeObserver(measure);
		watch.observe(area);
		// Its content changes size when rows do.
		if (area.firstElementChild) watch.observe(area.firstElementChild);
		return () => watch.disconnect();
	});
</script>

<div class={['wrap', { left, right }]}>
	<!-- svelte-ignore a11y_no_noninteractive_tabindex (lets keyboard users scroll it) -->
	<div class={['area', { tall }]} tabindex="0" role="region" aria-label={label} bind:this={area} onscroll={measure}>{@render children()}</div>
</div>

<style>
	.wrap {
		position: relative;
		min-width: 0;
	}
	.area {
		/* Holds hidden captions, which are placed absolutely, inside the scrolled box. */
		position: relative;
		overflow-x: auto;
		background: var(--surface);
	}
	.wrap::before,
	.wrap::after {
		content: '';
		position: absolute;
		z-index: 3;
		inset-block: 0;
		width: 1.25rem;
		opacity: 0;
		pointer-events: none;
		transition: opacity 0.15s;
	}
	.wrap::before {
		left: 0;
		background: linear-gradient(to right, var(--shade), transparent);
	}
	.wrap::after {
		right: 0;
		background: linear-gradient(to left, var(--shade), transparent);
	}
	.left::before,
	.right::after {
		opacity: 1;
	}
	/* Not on phones or short windows, where a second scrolling box would catch the page's own scroll. */
	@media (min-width: 56rem) and (min-height: 40rem) {
		.tall {
			max-height: 80vh;
			overflow-y: auto;
		}
	}
</style>
