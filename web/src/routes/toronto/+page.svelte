<script lang="ts">
	import LevelPage from '#lib/components/LevelPage.svelte';
	let { data } = $props();
</script>

<LevelPage
	level="toronto"
	title="City of Toronto"
	intro="What the City spends and the budgets it approves, by year, sector and division. The fiscal year runs January to December."
	bodies="City divisions"
	timelineNote="These are approved budgets, one point per year."
	result={data.result}
/>
