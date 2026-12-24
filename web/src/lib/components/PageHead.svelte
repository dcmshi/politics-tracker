<!-- What a browser tab, a search result and a shared link say about a page. -->
<script lang="ts">
	import { SITE_ABOUT, SITE_NAME } from '#lib/config.ts';
	let { title, description }: { title: string; description?: string } = $props();
	const full = $derived(`${title} | ${SITE_NAME}`);
	const text = $derived(description ? `${description.replace(/\.?$/, '.')} ${SITE_ABOUT}` : SITE_ABOUT);
</script>

<svelte:head>
	<title>{full}</title>
	<meta name="description" content={text} />
	<meta property="og:type" content="website" />
	<meta property="og:site_name" content={SITE_NAME} />
	<meta property="og:locale" content="en_CA" />
	<meta property="og:title" content={title} />
	<meta property="og:description" content={text} />
	<meta name="twitter:card" content="summary" />
</svelte:head>
