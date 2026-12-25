<!--
	One headline number: what, how much, for when, and how it is counted. That last line opens to
	what the count takes in, the total a share is of, and the source.
-->
<script lang="ts">
	import type { Stat } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	let { stat }: { stat: Stat } = $props();

	const prior = $derived(fmt.keepYears(stat.prior_label ?? ''));
	/** A count has no dollars to explain, only a source. */
	const basis = $derived(stat.unit === 'count' ? null : stat.source.basis);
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
		{fmt.keepYears(stat.period_label)}{#if change}<span class="change">
				{change.dir === 0
					? `No change from ${prior}`
					: `${change.dir > 0 ? '▲ Up' : '▼ Down'} ${change.text} from ${prior}`}</span
			>{/if}
	</dd>
	<dd class="how">
		<details>
			<summary>{basis ? `Counted as ${basis.label}` : 'Source'}</summary>
			{#if basis}<p>{basis.definition}</p>{/if}
			{#if stat.wholes.length}<p>Total: {stat.wholes.map((w) => `${fmt.cadCompact(w.amount)} (${fmt.keepYears(w.period_label)})`).join('; ')}.</p>{/if}
			<p>
				{#if basis}Source:{/if}
				{#if /^https?:\/\//.test(stat.source.url)}<a href={stat.source.url} rel="external noopener">{stat.source.name}</a>{:else}{stat.source.name}{/if}
			</p>
		</details>
	</dd>
</div>

<style>
	.card {
		background: var(--surface);
		padding: var(--s4);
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
	.how {
		margin-top: auto;
		padding-top: var(--s1);
		font-size: var(--text-xs);
		line-height: 1.4;
		color: var(--ink-2);
	}
	summary {
		cursor: pointer;
	}
	summary:hover {
		color: var(--ink);
	}
	.how p {
		margin-top: var(--s1);
	}
	/* One compact line per number: name and period on the left, value on the right. */
	@media (max-width: 40rem) {
		.card {
			display: grid;
			grid-template-columns: minmax(0, 1fr) auto;
			column-gap: var(--s3);
			padding: var(--s2) var(--s4);
		}
		.value {
			grid-area: 1 / 2 / span 2;
			align-self: center;
			font-size: 1.375rem;
		}
		.sub {
			grid-column: 1;
			line-height: 1.35;
		}
		.how {
			grid-column: 1 / -1;
			padding-top: 0;
		}
		summary {
			padding-block: 0.3rem;
			min-height: var(--tap);
		}
		.change {
			display: inline;
		}
		.change::before {
			content: ' · ';
		}
	}
</style>
