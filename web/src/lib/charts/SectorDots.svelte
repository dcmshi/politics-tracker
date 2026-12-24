<!-- One row per sector, one dot per government, in dollars per resident of that government. -->
<script lang="ts">
	import type { Column } from '#lib/components/DataTable.svelte';
	import { LEVELS, LEVEL_KEYS } from '#lib/data/levels.ts';
	import type { SectorLevelRow, SectorsByLevelData } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { levelCssColor } from '#lib/design/palette.ts';
	import ChartFrame from './ChartFrame.svelte';
	import DotRows, { type Dot } from './marks/DotRows.svelte';
	import { altText } from './options.ts';

	let { title, description, data }: { title: string; description: string; data: SectorsByLevelData | null | undefined } = $props();
	const SHAPES = ['circle', 'square', 'diamond', 'ring'] as const;
	const rows = $derived(data?.rows ?? []);
	const columns: Column<SectorLevelRow>[] = [
		{ key: 'label', label: 'Sector' },
		...LEVEL_KEYS.map((l) => ({ key: l, label: LEVELS[l].label, format: 'cad_compact' as const })),
		...LEVEL_KEYS.map((l) => ({ key: `${l}_per_capita` as const, label: `${LEVELS[l].label}, per person`, format: 'cad' as const }))
	];
</script>

<ChartFrame {title} description="{description}{data ? ` ${data.period_label}.` : ''}" block={data} empty={!rows.length} table={{ columns, rows }}>
	<DotRows
		format={fmt.cadCompact}
		label={altText('Dot plot', title, data, description)}
		rows={rows.map((r) => ({
			label: r.label,
			dots: LEVEL_KEYS.flatMap((l, i): Dot[] => {
				const value = r[`${l}_per_capita`];
				return value === null ? [] : [{ name: LEVELS[l].label, value, color: levelCssColor(l), shape: SHAPES[i % SHAPES.length] }];
			})
		}))}
	/>
</ChartFrame>
