<!-- Two values of the same thing, joined: how far each moved. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import type { DumbbellData, DumbbellRow } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import ChartFrame from './ChartFrame.svelte';
	import DotRows from './marks/DotRows.svelte';
	import { altText } from './options.ts';

	let { title, description, data }: { title: string; description: string; data: DumbbellData | null | undefined } = $props();
	const rows = $derived(data?.rows ?? []);
	const columns: Column<DumbbellRow>[] = $derived([
		{ key: 'label', label: 'Name', wide: true },
		{ key: 'note', label: 'Details', wide: true },
		{ key: 'start', label: data?.start_label ?? '', format: 'cad' },
		{ key: 'end', label: data?.end_label ?? '', format: 'cad' }
	]);
</script>

<ChartFrame {title} {description} block={data} empty={!rows.length} table={{ columns, rows }}>
	<DotRows
		joined
		format={fmt.cadCompact}
		label={altText('Dumbbell chart', title, data, description)}
		rows={rows.map((r) => ({
			label: r.label,
			note: r.note,
			value: `+${fmt.cadCompact(r.end - r.start)}`,
			dots: [
				{ name: data!.start_label, value: r.start, color: 'var(--pair-2)', shape: 'ring' },
				{ name: data!.end_label, value: r.end, color: 'var(--mark)' }
			]
		}))}
	/>
</ChartFrame>
