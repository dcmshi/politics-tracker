<!-- Share of targets met per department, against the share for all departments. Ordered by number of targets, which is not a ranking of results. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { TargetDepartmentRow, TargetsByDepartmentData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import DotRows from './marks/DotRows.svelte';
	import { altText } from './options.ts';

	let { title, data }: { title: string; data: TargetsByDepartmentData | null | undefined } = $props();
	const FIRST = 15;
	let all = $state(false);
	const rows = $derived(data?.rows ?? []);
	const shown = $derived(all ? rows : rows.slice(0, FIRST));
	const description = $derived(
		`Share of targets met, of those with a result, most targets first.${data ? ` ${data.fiscal_year}. ${data.left_out} departments with fewer than ${data.min_targets} such targets are left out.` : ''}`
	);
	const columns: Column<TargetDepartmentRow>[] = [
		{ key: 'organization', label: 'Department', wide: true },
		{ key: 'met', label: 'Targets met', format: 'count' },
		{ key: 'assessed', label: 'Targets with a result', format: 'count' },
		{ key: 'share_met', label: 'Share met', format: 'percent' }
	];
</script>

<ChartFrame {title} {description} block={data} empty={!rows.length} table={{ columns, rows }}>
	<DotRows
		max={1}
		format={(v) => fmt.percent(v, 0)}
		label={altText('Dot plot', title, data, description)}
		guide={{ value: data!.overall, label: `All departments together: ${fmt.percent(data!.overall, 0)}` }}
		rows={shown.map((r) => ({
			label: r.organization,
			value: `${r.met} of ${r.assessed}`,
			dots: [{ name: 'Share met', value: r.share_met, color: 'var(--mark)' }]
		}))}
	/>
	{#if rows.length > FIRST}
		<div><button class="btn" aria-expanded={all} onclick={() => (all = !all)}>{all ? 'Show fewer' : `Show all ${rows.length} departments`}</button></div>
	{/if}
</ChartFrame>
