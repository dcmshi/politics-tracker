<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import PageHead from '#lib/components/PageHead.svelte';

	const heading = $derived(page.status === 404 ? 'Page not found' : 'This page did not load');
</script>

<PageHead title={heading} />
<h1>{heading}</h1>
<p>
	{page.status === 404 ? 'No page exists at this address.' : 'Something went wrong while loading it.'}
	<a href={resolve('/')}>Go to the overview</a>
</p>

<style>
	p {
		margin-top: 1rem;
	}
</style>
