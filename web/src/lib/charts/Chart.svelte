<!-- Draws one ECharts option. Loads the library only when the chart nears the screen; handles resizing and theme changes. -->
<script lang="ts">
	import type { EChartsCoreOption, EChartsType } from 'echarts/core';
	import { readChartTheme, theme, type ChartTheme } from '#lib/design/theme.svelte.ts';
	import { whenNear } from './when-near.ts';

	interface Props {
		/** Builds the option. `narrow` is true below about 560px. */
		option: (t: ChartTheme, narrow: boolean) => EChartsCoreOption;
		/** Spoken description, stating the finding: see altText() in options.ts. */
		label: string;
		height?: number;
		/** Below this width the chart scrolls sideways instead of squeezing. */
		minWidth?: number;
	}
	let { option, label, height = 340, minWidth = 0 }: Props = $props();

	let host: HTMLDivElement;
	let chart = $state.raw<EChartsType | null>(null);
	let width = $state(0);
	let failed = $state(false);
	const narrow = $derived(width > 0 && width < 560);

	$effect(() => {
		let disposed = false;
		let instance: EChartsType | undefined;
		const observer = new ResizeObserver(([entry]) => {
			width = entry.contentRect.width;
			instance?.resize();
		});
		observer.observe(host);
		const cancel = whenNear(host, () => {
			import('./echarts.ts')
				.then(({ init }) => {
					if (disposed) return;
					instance = init(host);
					chart = instance;
				})
				.catch(() => (failed = true));
		});
		return () => {
			disposed = true;
			observer.disconnect();
			cancel();
			instance?.dispose();
			chart = null;
		};
	});

	$effect(() => {
		if (!chart) return;
		void theme.version;
		const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
		chart.setOption(
			{ animation: !reduced, animationDuration: 350, aria: { enabled: true, label: { description: label } }, ...option(readChartTheme(), narrow) },
			{ notMerge: true }
		);
	});
</script>

<div class="scroll">
	<div class="host" role="img" aria-label={label} style:height="{height}px" style:min-width="{minWidth}px" bind:this={host}></div>
	{#if failed}<p>The chart could not be drawn. The figures are available under “Show table”.</p>{/if}
</div>

<style>
	.scroll {
		overflow-x: auto;
	}
	.host {
		width: 100%;
	}
	p {
		color: var(--ink-2);
		font-size: var(--text-sm);
	}
</style>
