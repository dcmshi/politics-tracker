<script lang="ts">
	import LevelPage from '#lib/components/LevelPage.svelte';
	let { data } = $props();
</script>

<LevelPage
	level="toronto"
	title="City of Toronto"
	intro="City spending by year, sector and division. The fiscal year runs January to December."
	bodies="City divisions"
	timelineNote="Toronto publishes operating budgets once a year, so there is one point per year."
	result={data.result}
/>
