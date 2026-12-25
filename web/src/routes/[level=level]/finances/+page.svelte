<script lang="ts">
	import FinancesPage from '#lib/components/FinancesPage.svelte';
	let { data } = $props();
</script>

<!-- A new page per government: switches and searches do not carry over. -->
{#key data.level}<FinancesPage level={data.level} result={data.result} />{/key}
