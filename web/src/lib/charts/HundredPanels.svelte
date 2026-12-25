<!-- "Where each $100 goes": one panel per government on one shared axis. A phone shows one at a time. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import LevelFlag from '#lib/components/LevelFlag.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import { LEVELS } from '#lib/data/levels.ts';
	import type { HundredData, Level } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { levelCssColor } from '#lib/design/palette.ts';
	import ChartFrame from './ChartFrame.svelte';
	import { altText } from './options.ts';
	import { stepped } from './scale.ts';

	interface Props {
		title: string;
		description: string;
		data: HundredData | null | undefined;
	}
	let { title, description, data }: Props = $props();

	const panels = $derived(data?.panels ?? []);
	/** In steps of $25 and at least to $50, so the axis does not jump when a share moves a little. */
	const scale = $derived(stepped(0.25, Math.max(0.5, ...panels.flatMap((p) => p.rows.map((r) => r.value)))));
	/** Shares are worked out from the dollars: the exported fraction is already rounded. */
	const part = (amount: number, total: number) => amount / total;

	let chosen = $state<Level | null>(null);
	const shown = $derived(panels.some((p) => p.level === chosen) ? chosen! : (panels[0]?.level ?? 'federal'));

	const rows = $derived(panels.flatMap((p) => p.rows.map((r) => ({ level: p.level, period: p.period_label, label: r.label, value: r.value, amount: r.amount }))));
	const columns: Column<(typeof rows)[number]>[] = [
		{ key: 'level', label: 'Government', format: 'level' },
		{ key: 'period', label: 'Year' },
		{ key: 'label', label: 'Sector' },
		{ key: 'value', label: 'Share of spending', format: 'percent' },
		{ key: 'amount', label: 'Amount', format: 'cad' }
	];
</script>

<ChartFrame {title} {description} block={data} empty={!panels.length} table={{ columns, rows }}>
	{#snippet controls()}
		{#if panels.length > 1}
			<div class="switch">
				<Segmented legend="Government shown" bind:value={() => shown, (v) => (chosen = v)} options={panels.map((p) => ({ value: p.level, label: LEVELS[p.level].label }))} />
			</div>
		{/if}
	{/snippet}
	<div class="panels" role="group" aria-label={altText('Bar charts', title, data, description)}>
		{#each panels as p (p.level)}
			<section class={{ shown: p.level === shown }} style:--fill={levelCssColor(p.level)}>
				<h4><span>{LEVELS[p.level].title}</span><LevelFlag level={p.level} height="1.5rem" /></h4>
				<p>{p.period_label} · {fmt.cadCompact(p.total)} in total</p>
				<ol>
					{#each p.rows as r (r.sector)}
						<!-- svelte-ignore a11y_no_noninteractive_tabindex (keyboard users get the dollar amount too) -->
						<li tabindex="0" data-tip="{fmt.cadCompact(r.amount)}, or {fmt.percent(part(r.amount, p.total))} of the total">
							<span>{r.label}</span>
							<span class="track"><span class="bar" style:width="{scale.at(r.value)}%"></span></span>
							<b>{fmt.perHundred(part(r.amount, p.total))}</b>
						</li>
					{/each}
				</ol>
				<div class="axis" aria-hidden="true">
					<span></span><span class="track">{#each scale.ticks as t (t)}<i style:left="{scale.at(t)}%">${(t * 100).toFixed(0)}</i>{/each}</span><span></span>
				</div>
			</section>
		{/each}
	</div>
</ChartFrame>

<style>
	.switch {
		display: none;
	}
	.panels {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(17.25rem, 1fr));
		gap: var(--s5);
	}
	/* The flag sits at the far end of the line, apart from the government's name. */
	h4 {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--s3);
		min-height: 1.5rem;
		margin: 0;
		font-size: var(--text-md);
	}
	h4 span::before {
		content: '';
		display: inline-block;
		width: 0.65em;
		height: 0.65em;
		border-radius: 2px;
		background: var(--fill);
		margin-right: 0.4em;
	}
	p {
		font-size: var(--text-sm);
		color: var(--ink-2);
	}
	ol {
		list-style: none;
		padding: 0;
		margin-top: var(--s2);
	}
	li,
	.axis {
		display: grid;
		grid-template-columns: 8.5rem 1fr 2.2rem;
		gap: var(--s2);
		align-items: center;
		font-size: var(--text-sm);
		line-height: 1.25;
	}
	li {
		padding: 0.22rem 0;
	}
	li:hover {
		background: var(--surface-2);
	}
	.track {
		position: relative;
		height: 14px;
		border-left: 1px solid var(--axis);
	}
	.bar {
		display: block;
		height: 100%;
		min-width: 2px;
		border-radius: 0 4px 4px 0;
		background: var(--fill);
	}
	b {
		text-align: right;
		font-variant-numeric: tabular-nums;
	}
	.axis .track {
		border: 0;
	}
	.axis i {
		position: absolute;
		transform: translateX(-50%);
		font-style: normal;
		font-size: 0.75rem;
		color: var(--ink-2);
	}
	@media (max-width: 40rem) {
		.switch {
			display: block;
		}
		section:not(.shown) {
			display: none;
		}
	}
</style>
