<!-- The site's mark: a red maple leaf, as tall as the text beside it unless given a size. Decoration only, so hidden from screen readers. -->
<script lang="ts">
	import { LEAF_PATH } from '#lib/design/maple-leaf.ts';
	let { size = '1em' }: { size?: string } = $props();
</script>

<svg viewBox="0 0 100 100" style:width={size} style:height={size} aria-hidden="true"><path d={LEAF_PATH} /></svg>

<style>
	svg {
		display: inline-block;
		flex: none;
		fill: var(--brand);
	}
</style>
