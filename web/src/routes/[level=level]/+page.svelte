<script lang="ts">
	import LevelPage from '#lib/components/LevelPage.svelte';
	let { data } = $props();
</script>

<!-- A new page per government: switches and searches do not carry over. -->
{#key data.level}<LevelPage level={data.level} result={data.result} />{/key}
