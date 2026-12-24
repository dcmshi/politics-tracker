<!--
	The national flag: red, white, red in the ratio 1:2:1, twice as wide as it is high.
	Decoration only: the words beside it name the country.
	Do not put it beside a government's name: together they would read as an official signature.
-->
<script lang="ts">
	import { LEAF_PATH } from '#lib/design/maple-leaf.ts';
	let { height = '1em' }: { height?: string } = $props();
</script>

<svg viewBox="0 0 200 100" style:height aria-hidden="true">
	<rect width="200" height="100" class="white" />
	<path d="M0 0h50v100H0zM150 0h50v100h-50z" />
	<path d={LEAF_PATH} transform="translate(60.5 10.5) scale(0.79)" />
</svg>

<style>
	svg {
		display: inline-block;
		flex: none;
		aspect-ratio: 2;
		fill: var(--flag-red);
		/* Keeps the white part visible on a white page. */
		outline: 1px solid var(--rule);
	}
	.white {
		fill: #ffffff;
	}
</style>
