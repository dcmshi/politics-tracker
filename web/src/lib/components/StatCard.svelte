<script lang="ts">
	import type { Stat } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { stat }: { stat: Stat } = $props();

	const change = $derived.by(() => {
		const { value, prior_value: prior, unit } = stat;
		if (value === null || prior === null) return null;
		// Two percentages are compared in points, not as a percentage of a percentage.
		if (unit === 'percent') {
			const pts = (value - prior) * 100;
			return { dir: Math.sign(Number(pts.toFixed(1))), text: `${Math.abs(pts).toFixed(1)} points` };
		}
		if (prior === 0) return null;
		const f = (value - prior) / Math.abs(prior);
		return { dir: Math.sign(Number((f * 100).toFixed(1))), text: fmt.percent(Math.abs(f)) };
	});
</script>

<div class="card">
	<dt>{stat.label}</dt>
	<dd class="value" title={fmt.byUnit(stat.value, stat.unit, true)}>{fmt.byUnit(stat.value, stat.unit, stat.unit === 'percent')}</dd>
	<dd class="sub">
		{stat.period_label}{#if change}<span class="change">
				{change.dir === 0
					? `No change from ${stat.prior_label}`
					: `${change.dir > 0 ? '▲ Up' : '▼ Down'} ${change.text} from ${stat.prior_label}`}</span
			>{/if}
	</dd>
	<dd class="source">
		{#if /^https?:\/\//.test(stat.source.url)}<a href={stat.source.url} rel="external noopener">{stat.source.name}</a>{:else}{stat.source.name}{/if}
	</dd>
</div>

<style>
	.card {
		background: var(--surface);
		padding: var(--s4) var(--s5);
		display: flex;
		flex-direction: column;
	}
	dt {
		font-size: var(--text-sm);
		font-weight: 550;
	}
	.value {
		font-size: 2rem;
		font-weight: 700;
		letter-spacing: -0.03em;
		line-height: 1.25;
	}
	.sub {
		font-size: var(--text-xs);
		color: var(--ink-2);
	}
	/* Neutral on purpose: spending going up is neither good nor bad by itself. */
	.change {
		display: block;
		color: var(--ink);
	}
	.source {
		font-size: var(--text-xs);
		margin-top: auto;
		padding-top: var(--s2);
	}
	.source a {
		color: var(--ink-2);
	}
</style>
