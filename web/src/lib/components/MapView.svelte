<!--
	Points and/or shaded areas over bundled boundaries. Nothing is requested from an
	outside tile server, so visitors are not exposed to a third party.
-->
<script lang="ts">
	import type { FeatureCollection } from 'geojson';
	import type { Map as MapLibreMap, StyleSpecification } from 'maplibre-gl';
	import { asset } from '$app/paths';
	import type { AreaMapData, Level } from '#lib/data/types.ts';
	import * as fmt from '#lib/design/format.ts';
	import { levelCssColor } from '#lib/design/palette.ts';
	import { readChartTheme, theme, type ChartTheme } from '#lib/design/theme.svelte.ts';

	export interface MapPoint {
		longitude: number;
		latitude: number;
		level: Level;
		title: string;
		/** Sets the circle size. */
		amount: number | null;
		/** Lines for the popup. */
		details: string[];
	}
	interface Props {
		/** Spoken description of the map. */
		label: string;
		points?: MapPoint[];
		areas?: AreaMapData | null;
		view?: 'canada' | 'ontario' | 'toronto';
		height?: number;
	}
	let { label, points = [], areas = null, view = 'canada', height = 480 }: Props = $props();

	const BOUNDS: Record<NonNullable<Props['view']>, [number, number, number, number]> = {
		canada: [-139, 42, -53, 62],
		ontario: [-95.2, 41.6, -74.3, 52],
		toronto: [-79.65, 43.57, -79.1, 43.87]
	};
	const CITIES: [string, number, number][] = [
		['Vancouver', -123.12, 49.28],
		['Edmonton', -113.49, 53.55],
		['Winnipeg', -97.14, 49.9],
		['Thunder Bay', -89.25, 48.38],
		['Sudbury', -80.99, 46.49],
		['Toronto', -79.38, 43.65],
		['Ottawa', -75.7, 45.42],
		['Montréal', -73.57, 45.5],
		['Halifax', -63.57, 44.65]
	];

	let host = $state.raw<HTMLDivElement>();
	let map = $state.raw<MapLibreMap | null>(null);
	let geo = $state.raw<{ provinces: FeatureCollection; us: FeatureCollection; wards: FeatureCollection } | null>(null);
	let failed = $state(false);

	/** Upper edges of five equal-count classes, so one large ward does not wash out the rest. */
	const breaks = $derived.by(() => {
		const v = (areas?.areas ?? []).flatMap((a) => (a.value === null ? [] : [a.value])).sort((a, b) => a - b);
		if (v.length < 5) return v.length ? [v[v.length - 1]] : [];
		return [...new Set([0.2, 0.4, 0.6, 0.8, 1].map((q) => v[Math.ceil(q * v.length) - 1]))];
	});
	const classOf = (v: number) => breaks.findIndex((b) => v <= b);
	const levels = $derived([...new Set(points.map((p) => p.level))]);

	const pointData: FeatureCollection = $derived.by(() => {
		const max = Math.max(...points.map((p) => p.amount ?? 0), 1);
		return {
			type: 'FeatureCollection',
			// Large circles first, so small ones sit on top and stay clickable.
			features: points
				.map((p, i) => ({ p, i }))
				.sort((a, b) => (b.p.amount ?? 0) - (a.p.amount ?? 0))
				.map(({ p, i }) => ({
					type: 'Feature' as const,
					properties: { i, level: p.level, r: 5 + 17 * Math.sqrt((p.amount ?? 0) / max) },
					geometry: { type: 'Point' as const, coordinates: [p.longitude, p.latitude] }
				}))
		};
	});

	const wardData: FeatureCollection | null = $derived.by(() => {
		if (!geo) return null;
		const values = new Map((areas?.areas ?? []).map((a) => [a.code, a.value]));
		return {
			type: 'FeatureCollection',
			features: geo.wards.features.map((f) => {
				const v = values.get(f.properties?.code) ?? null;
				return { ...f, properties: { ...f.properties, value: v, cls: v === null ? -1 : classOf(v) } };
			})
		};
	});

	function style(t: ChartTheme): StyleSpecification {
		return {
			version: 8,
			sources: {
				us: { type: 'geojson', data: geo!.us },
				provinces: { type: 'geojson', data: geo!.provinces, attribution: 'Natural Earth' },
				wards: { type: 'geojson', data: wardData!, attribution: 'City of Toronto (Open Government Licence)' },
				points: { type: 'geojson', data: pointData }
			},
			layers: [
				{ id: 'water', type: 'background', paint: { 'background-color': t.surface2 } },
				{ id: 'us', type: 'fill', source: 'us', paint: { 'fill-color': t.rule } },
				{ id: 'land', type: 'fill', source: 'provinces', paint: { 'fill-color': t.surface } },
				{ id: 'borders', type: 'line', source: 'provinces', paint: { 'line-color': t.axis, 'line-width': 1 } },
				...(areas
					? [
							{
								id: 'areas',
								type: 'fill' as const,
								source: 'wards',
								paint: {
									'fill-color': [
										'match',
										['get', 'cls'],
										...t.seq.flatMap((c, i) => [i, c]),
										t.surface2
									] as unknown as string
								}
							}
						]
					: []),
				{
					id: 'ward-lines',
					type: 'line',
					source: 'wards',
					minzoom: areas ? 0 : 8,
					paint: { 'line-color': areas ? t.surface : t.axis, 'line-width': 1 }
				},
				{
					id: 'points',
					type: 'circle',
					source: 'points',
					paint: {
						'circle-radius': ['get', 'r'],
						'circle-color': ['match', ['get', 'level'], 'federal', t.cat[0], 'ontario', t.cat[1], 'toronto', t.cat[2], t.other],
						'circle-opacity': 0.8,
						'circle-stroke-color': t.surface,
						'circle-stroke-width': 1.5
					}
				}
			]
		};
	}

	$effect(() => {
		let disposed = false;
		let instance: MapLibreMap | undefined;
		(async () => {
			const load = async (file: 'geo/canada-provinces.geojson' | 'geo/us-land.geojson' | 'geo/toronto-wards.geojson') => {
				const r = await fetch(asset(file));
				if (!r.ok) throw new Error(`${file}: HTTP ${r.status}`);
				return (await r.json()) as FeatureCollection;
			};
			const [gl, worker, provinces, us, wards] = await Promise.all([
				import('maplibre-gl'),
				import('maplibre-gl/dist/maplibre-gl-worker.mjs?url'),
				load('geo/canada-provinces.geojson'),
				load('geo/us-land.geojson'),
				load('geo/toronto-wards.geojson'),
				import('maplibre-gl/dist/maplibre-gl.css')
			]);
			if (disposed) return;
			gl.setWorkerUrl(new URL(worker.default, location.href).href);
			geo = { provinces, us, wards };
			instance = new gl.Map({
				container: host!,
				bounds: BOUNDS[view],
				fitBoundsOptions: { padding: 12 },
				// Ctrl + scroll or two fingers to zoom, so the page still scrolls normally.
				cooperativeGestures: true,
				dragRotate: false,
				attributionControl: { compact: true }
			});
			instance.addControl(new gl.NavigationControl({ showCompass: false }), 'top-right');
			for (const [name, lng, lat] of view === 'toronto' ? [] : CITIES) {
				const el = document.createElement('span');
				el.className = 'map-city';
				el.textContent = name;
				el.setAttribute('aria-hidden', 'true');
				new gl.Marker({ element: el, anchor: 'top' }).setLngLat([lng, lat]).addTo(instance);
			}

			const popup = new gl.Popup({ maxWidth: '300px' });
			const show = (at: { lng: number; lat: number }, title: string, lines: string[]) => {
				const box = document.createElement('div');
				const strong = document.createElement('strong');
				strong.textContent = title;
				box.append(strong);
				for (const line of lines) {
					const p = document.createElement('div');
					p.textContent = line;
					box.append(p);
				}
				popup.setLngLat(at).setDOMContent(box).addTo(instance!);
			};
			instance.on('click', (e) => {
				const has = (id: string) => !!instance!.getLayer(id);
				const hit = (id: string) => (has(id) ? instance!.queryRenderedFeatures(e.point, { layers: [id] })[0] : undefined);
				const point = hit('points');
				if (point) {
					const p = points[point.properties.i];
					return show({ lng: p.longitude, lat: p.latitude }, p.title, [fmt.LEVEL_LABEL[p.level], ...p.details]);
				}
				const area = hit('areas');
				if (area && areas) {
					const a = areas.areas.find((x) => x.code === area.properties.code);
					show(e.lngLat, a?.name ?? area.properties.name, [`${fmt.byUnit(a?.value, areas.unit, true)} (${areas.period_label})`]);
				}
			});
			instance.on('mousemove', (e) => {
				const layers = ['points', 'areas'].filter((id) => instance!.getLayer(id));
				const over = layers.length > 0 && instance!.queryRenderedFeatures(e.point, { layers }).length > 0;
				instance!.getCanvas().style.cursor = over ? 'pointer' : '';
			});
			map = instance;
		})().catch((e) => {
			// Most often: the browser has no WebGL2.
			console.warn('Map could not start:', e);
			failed = true;
		});
		return () => {
			disposed = true;
			map = null;
			instance?.remove();
		};
	});

	$effect(() => {
		if (!map || !geo) return;
		void theme.version;
		map.setStyle(style(readChartTheme()));
	});
	$effect(() => {
		map?.fitBounds(BOUNDS[view], { padding: 12, animate: false });
	});
</script>

<div class="wrap">
	{#if failed}
		<p class="failed">The map could not start in this browser. The same records are listed in the table.</p>
	{:else}
		<div class="host" role="region" aria-label={label} style:height="{height}px" bind:this={host}></div>
	{/if}

	{#if points.length}
		<ul>
			{#each levels as level (level)}
				<li><span class="key round" style:background={levelCssColor(level)}></span>{fmt.LEVEL_LABEL[level]}</li>
			{/each}
			<li>Larger circles are larger amounts. Select a circle for details.</li>
		</ul>
	{/if}
	{#if areas && breaks.length}
		<ul>
			{#each breaks as b, i (b)}
				<li>
					<span class="key" style:background="var(--seq-{i + 1})"></span>{i === 0 ? 'Up to' : 'to'}
					{fmt.byUnit(b, areas.unit)}
				</li>
			{/each}
			<li>Select an area for its figure.</li>
		</ul>
	{/if}
</div>

<style>
	.wrap {
		display: grid;
		gap: var(--s3);
		min-width: 0;
	}
	.host {
		border: 1px solid var(--rule);
		border-radius: var(--radius);
		overflow: hidden;
	}
	.failed {
		padding: var(--s5);
		background: var(--surface-2);
		border-radius: var(--radius);
		color: var(--ink-2);
	}
	ul {
		list-style: none;
		padding: 0;
		display: flex;
		flex-wrap: wrap;
		gap: var(--s1) var(--s4);
		font-size: var(--text-sm);
	}
	.key {
		display: inline-block;
		width: 12px;
		height: 12px;
		border-radius: 2px;
		margin-right: var(--s2);
	}
	.round {
		border-radius: 50%;
	}
	.host :global(.map-city) {
		font-size: 0.75rem;
		color: var(--ink-2);
		pointer-events: none;
		padding-top: 0.6rem;
	}
	.host :global(.maplibregl-popup-content) {
		background: var(--surface);
		color: var(--ink);
		font-family: var(--font);
		font-size: var(--text-sm);
		padding: var(--s3) var(--s5) var(--s3) var(--s4);
		border-radius: var(--radius);
	}
	.host :global(.maplibregl-popup-anchor-bottom .maplibregl-popup-tip) {
		border-top-color: var(--surface);
	}
	.host :global(.maplibregl-popup-anchor-top .maplibregl-popup-tip) {
		border-bottom-color: var(--surface);
	}
	.host :global(.maplibregl-popup-close-button) {
		color: var(--ink);
		width: 1.5rem;
		height: 1.5rem;
	}
</style>
