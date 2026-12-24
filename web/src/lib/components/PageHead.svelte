<!-- What a browser tab, a search result and a shared link say about a page. -->
<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { PREVIEW, SITE_ABOUT, SITE_NAME, SITE_URL } from '#lib/config.ts';
	let { title, description }: { title: string; description?: string } = $props();
	const full = $derived(`${title} | ${SITE_NAME}`);
	const text = $derived(description ? `${description.replace(/\.?$/, '.')} ${SITE_ABOUT}` : SITE_ABOUT);
	/** Where the page is published, without its choices (`?year=…`): those are views of one page. */
	const address = $derived(`${SITE_URL}/${page.url.pathname.slice(new URL(resolve('/'), page.url.href).pathname.length)}`);
	const image = `${SITE_URL}${PREVIEW.path}`;
</script>

<svelte:head>
	<title>{full}</title>
	<meta name="description" content={text} />
	<meta property="og:type" content="website" />
	<meta property="og:site_name" content={SITE_NAME} />
	<meta property="og:locale" content="en_CA" />
	<meta property="og:title" content={title} />
	<meta property="og:description" content={text} />
	<meta property="og:image" content={image} />
	<meta property="og:image:type" content="image/png" />
	<meta property="og:image:width" content={String(PREVIEW.width)} />
	<meta property="og:image:height" content={String(PREVIEW.height)} />
	<meta property="og:image:alt" content={PREVIEW.alt} />
	<meta name="twitter:card" content="summary_large_image" />
	<meta name="twitter:image" content={image} />
	<meta name="twitter:image:alt" content={PREVIEW.alt} />
	{#if !page.error}
		<link rel="canonical" href={address} />
		<meta property="og:url" content={address} />
	{/if}
</svelte:head>
