<script lang="ts">
	import type { Level } from '#lib/data/types.ts';
	import { LEVELS } from '#lib/data/levels.ts';
	import { levelCssColor } from '#lib/design/palette.ts';
	let { level }: { level: Level } = $props();
</script>

<span class="tag"><span class="key" style:background={levelCssColor(level)}></span>{LEVELS[level].label}</span>

<style>
	.tag {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		white-space: nowrap;
	}
	.key {
		width: 10px;
		height: 10px;
		border-radius: 2px;
	}
</style>
