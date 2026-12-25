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
		/** Places along the horizontal axis, oldest first, that the arrow keys read one by one. */
		stops?: string[];
		/** One place in words, for a screen reader. */
		say?: (stop: string) => string;
	}
	let { option, label, height = 340, minWidth = 0, stops = [], say = (stop) => stop }: Props = $props();

	let host: HTMLDivElement;
	let chart = $state.raw<EChartsType | null>(null);
	let width = $state(0);
	let failed = $state(false);
	const narrow = $derived(width > 0 && width < 560);

	let stop = $state<number | null>(null);
	const reading = $derived(Math.min(stop ?? stops.length - 1, stops.length - 1));
	function read(to: number | null) {
		stop = to === null ? null : Math.min(stops.length - 1, Math.max(0, to));
		if (stop === null) chart?.dispatchAction({ type: 'hideTip' });
		else chart?.dispatchAction({ type: 'showTip', x: Number(chart.convertToPixel({ xAxisIndex: 0 }, stops[stop])), y: height / 2 });
	}
	function key(event: KeyboardEvent) {
		const now = stop ?? stops.length;
		const to = { ArrowLeft: now - 1, ArrowDown: now - 1, ArrowRight: now + 1, ArrowUp: now + 1, Home: 0, End: stops.length - 1, Escape: null }[event.key];
		if (to === undefined) return;
		event.preventDefault();
		read(to);
	}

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
	{#if stops.length}
		<!-- Lets the mouse through: it is only for the keyboard. -->
		<div
			class="keys"
			role="slider"
			tabindex="0"
			aria-label="Read one period at a time"
			aria-valuemin="0"
			aria-valuemax={stops.length - 1}
			aria-valuenow={reading}
			aria-valuetext={say(stops[reading])}
			onkeydown={key}
			onblur={() => read(null)}
		></div>
	{/if}
	{#if failed}<p>The chart could not be drawn. The figures are available under “Show table”.</p>{/if}
</div>

<style>
	.keys {
		position: absolute;
		inset: 2px;
		pointer-events: none;
	}
	.scroll {
		position: relative;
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
