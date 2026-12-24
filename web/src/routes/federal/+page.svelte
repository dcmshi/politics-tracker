<script lang="ts">
	import LevelPage from '#lib/components/LevelPage.svelte';
	let { data } = $props();
</script>

<LevelPage
	level="federal"
	title="Government of Canada"
	intro="Federal spending by month, sector and department. The fiscal year runs April to March."
	bodies="Departments"
	timelineNote="Monthly figures are unaudited, and the last month of each fiscal year carries year-end adjustments."
	result={data.result}
/>
