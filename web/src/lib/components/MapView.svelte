<!--
	Points over bundled boundaries. Nothing is requested from an
	outside tile server, so visitors are not exposed to a third party.
-->
<script module lang="ts">
	/** Areas the map can open on: west, south, east, north. */
	export const MAP_AREAS = {
		canada: { label: 'Canada', bounds: [-139, 42, -53, 62] },
		ontario: { label: 'Ontario', bounds: [-95.2, 41.6, -74.3, 52] },
		toronto: { label: 'Toronto', bounds: [-79.65, 43.57, -79.1, 43.87] }
	} satisfies Record<string, { label: string; bounds: [number, number, number, number] }>;
	export type MapArea = keyof typeof MAP_AREAS;

	/** Largest circle, in pixels. Areas, not radii, are in proportion to dollars. */
	const MAX_RADIUS = 24;
	/** Smallest circle that can still be clicked. */
	const MIN_RADIUS = 2.5;
</script>

<script lang="ts">
	import type { FeatureCollection } from 'geojson';
	import type { Map as MapLibreMap, StyleSpecification } from 'maplibre-gl';
	import { asset } from '$app/paths';
	import { whenNear } from '#lib/charts/when-near.ts';
	import { LEVELS } from '#lib/data/levels.ts';
	import type { Level } from '#lib/data/types.ts';
	import { levelCssColor, seriesColor } from '#lib/design/palette.ts';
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
		points: MapPoint[];
		view?: MapArea;
		height?: number;
	}
	let { label, points, view = 'canada', height = 480 }: Props = $props();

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
					properties: { i, level: p.level, r: Math.max(MIN_RADIUS, MAX_RADIUS * Math.sqrt((p.amount ?? 0) / max)) },
					geometry: { type: 'Point' as const, coordinates: [p.longitude, p.latitude] }
				}))
		};
	});

	function style(t: ChartTheme): StyleSpecification {
		return {
			version: 8,
			sources: {
				us: { type: 'geojson', data: geo!.us },
				provinces: { type: 'geojson', data: geo!.provinces, attribution: 'Natural Earth' },
				wards: { type: 'geojson', data: geo!.wards, attribution: 'City of Toronto (Open Government Licence)' },
				points: { type: 'geojson', data: pointData }
			},
			layers: [
				{ id: 'water', type: 'background', paint: { 'background-color': t.surface2 } },
				{ id: 'us', type: 'fill', source: 'us', paint: { 'fill-color': t.rule } },
				{ id: 'land', type: 'fill', source: 'provinces', paint: { 'fill-color': t.surface } },
				{ id: 'borders', type: 'line', source: 'provinces', paint: { 'line-color': t.axis, 'line-width': 1 } },
				{
					id: 'ward-lines',
					type: 'line',
					source: 'wards',
					minzoom: 8,
					paint: { 'line-color': t.axis, 'line-width': 1 }
				},
				{
					id: 'points',
					type: 'circle',
					source: 'points',
					paint: {
						'circle-radius': ['get', 'r'],
						'circle-color': ['match', ['get', 'level'], ...levels.flatMap((l) => [l, seriesColor(t, l)]), seriesColor(t, 'other')] as unknown as string,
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
		const start = async () => {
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
				bounds: [...MAP_AREAS[view].bounds] as [number, number, number, number],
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
				const point = instance!.getLayer('points') && instance!.queryRenderedFeatures(e.point, { layers: ['points'] })[0];
				if (point) {
					const p = points[point.properties.i];
					show({ lng: p.longitude, lat: p.latitude }, p.title, [LEVELS[p.level].label, ...p.details]);
				}
			});
			instance.on('mousemove', (e) => {
				const over = !!instance!.getLayer('points') && instance!.queryRenderedFeatures(e.point, { layers: ['points'] }).length > 0;
				instance!.getCanvas().style.cursor = over ? 'pointer' : '';
			});
			map = instance;
		};
		const cancel = whenNear(host!, () => start().catch((e) => {
			// Most often: the browser has no WebGL2.
			console.warn('Map could not start:', e);
			failed = true;
		}));
		return () => {
			disposed = true;
			cancel();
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
		map?.fitBounds([...MAP_AREAS[view].bounds] as [number, number, number, number], { padding: 12, animate: false });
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
				<li><span class="key round" style:background={levelCssColor(level)}></span>{LEVELS[level].label}</li>
			{/each}
			<li>The area of a circle is its cost. Select a circle for details.</li>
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
