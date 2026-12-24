<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
</script>

<svelte:head><title>Page not found | Public Money Tracker</title></svelte:head>
<h1>{page.status === 404 ? 'Page not found' : 'This page did not load'}</h1>
<p>
	{page.status === 404 ? 'No page exists at this address.' : 'Something went wrong while loading it.'}
	<a href={resolve('/')}>Go to the overview</a>
</p>

<style>
	p {
		margin-top: 1rem;
	}
</style>
