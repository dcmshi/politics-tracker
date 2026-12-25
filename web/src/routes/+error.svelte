<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import PageHead from '#lib/components/PageHead.svelte';
	import WaysIn from '#lib/components/WaysIn.svelte';

	const heading = $derived(page.status === 404 ? 'Page not found' : 'This page did not load');
</script>

<PageHead title={heading} />
<h1>{heading}</h1>
<p>
	{page.status === 404 ? 'No page exists at this address.' : 'Something went wrong while loading it.'}
	<a href={resolve('/')}>Go to the overview</a>, or start from a question:
</p>
<WaysIn />

<style>
	p {
		margin-block: var(--s4);
	}
</style>
