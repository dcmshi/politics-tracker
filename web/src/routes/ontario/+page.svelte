<script lang="ts">
	import LevelPage from '#lib/components/LevelPage.svelte';
	let { data } = $props();
</script>

<LevelPage
	level="ontario"
	title="Ontario"
	intro="Provincial spending by quarter, sector and ministry. The fiscal year runs April to March."
	bodies="Ministries"
	timelineNote="Quarterly figures are unaudited. From 2024–25 they cover the broader public sector, so earlier years are not directly comparable."
	result={data.result}
/>
