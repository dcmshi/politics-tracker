<script lang="ts">
	import '@fontsource-variable/public-sans/wght.css';
	import '#lib/design/app.css';
	import { afterNavigate } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import favicon from '#lib/assets/favicon.svg';
	import Segmented from '#lib/components/Segmented.svelte';
	import { levelCssColor } from '#lib/design/palette.ts';
	import { theme, type ThemeChoice } from '#lib/design/theme.svelte.ts';

	let { children } = $props();

	const NAV = [
		{ heading: null, links: [{ to: '/', label: 'Overview' }] },
		{
			heading: 'Governments',
			links: [
				{ to: '/federal', label: 'Federal', level: 'federal' },
				{ to: '/ontario', label: 'Ontario', level: 'ontario' },
				{ to: '/toronto', label: 'Toronto', level: 'toronto' }
			]
		},
		{
			heading: 'Follow the money',
			links: [
				{ to: '/sectors', label: 'Sectors' },
				{ to: '/contracts', label: 'Contracts and grants' },
				{ to: '/infrastructure', label: 'Infrastructure map' },
				{ to: '/politicians', label: 'Politicians' },
				{ to: '/flags', label: 'Flags' }
			]
		},
		{ heading: null, links: [{ to: '/about', label: 'About the data' }] }
	] as const;

	let open = $state(false);
	afterNavigate(() => (open = false));

	let choice = $state<ThemeChoice>(theme.choice);
	$effect(() => {
		if (choice !== theme.choice) theme.set(choice);
	});
</script>

<svelte:head><link rel="icon" href={favicon} /></svelte:head>

<a class="skip" href="#main">Skip to content</a>
<div class="site">
	<aside>
		<div class="top">
			<a class="brand" href={resolve('/')}>Public Money Tracker</a>
			<button class="btn menu" aria-expanded={open} aria-controls="nav" onclick={() => (open = !open)}>Menu</button>
		</div>
		<nav id="nav" class={{ open }} aria-label="Main">
			{#each NAV as group, i (i)}
				<div>
					{#if group.heading}<h2>{group.heading}</h2>{/if}
					<ul>
						{#each group.links as link (link.to)}
							<li>
								<a href={resolve(link.to)} aria-current={page.route.id === link.to ? 'page' : undefined}>
									{#if 'level' in link}<span class="key" style:background={levelCssColor(link.level)}></span>{/if}{link.label}
								</a>
							</li>
						{/each}
					</ul>
				</div>
			{/each}
			<div class="theme">
				<Segmented
					legend="Colour theme"
					bind:value={choice}
					options={[
						{ value: 'system', label: 'Auto' },
						{ value: 'light', label: 'Light' },
						{ value: 'dark', label: 'Dark' }
					]}
				/>
			</div>
		</nav>
	</aside>
	<main id="main" tabindex="-1">{@render children()}</main>
</div>

<style>
	.skip {
		position: absolute;
		left: -999rem;
	}
	.skip:focus {
		left: var(--s3);
		top: var(--s3);
		background: var(--surface);
		padding: var(--s2) var(--s4);
		z-index: 10;
	}
	.site {
		display: grid;
		grid-template-columns: 15rem minmax(0, 1fr);
		min-height: 100vh;
	}
	aside {
		border-right: 1px solid var(--rule);
		padding: var(--s5) var(--s4);
		background: var(--surface);
	}
	nav {
		position: sticky;
		top: var(--s4);
		display: flex;
		flex-direction: column;
		gap: var(--s4);
		margin-top: var(--s5);
	}
	.brand {
		display: block;
		font-weight: 750;
		font-size: var(--text-lg);
		letter-spacing: -0.02em;
		line-height: 1.15;
		color: var(--ink);
		text-decoration: none;
		padding: 0 var(--s3);
	}
	nav h2 {
		font-size: var(--text-xs);
		font-weight: 550;
		letter-spacing: 0;
		color: var(--ink-2);
		padding: 0 var(--s3) var(--s1);
	}
	ul {
		list-style: none;
		padding: 0;
	}
	li a {
		display: flex;
		align-items: center;
		gap: var(--s2);
		padding: 0.35rem var(--s3);
		border-radius: var(--radius);
		color: var(--ink);
		text-decoration: none;
		font-size: var(--text-sm);
	}
	li a:hover {
		background: var(--surface-2);
	}
	li a[aria-current] {
		background: var(--surface-2);
		font-weight: 650;
	}
	.key {
		width: 10px;
		height: 10px;
		border-radius: 2px;
	}
	.theme {
		padding: var(--s3);
		border-top: 1px solid var(--rule);
	}
	.menu {
		display: none;
	}
	main {
		padding: var(--s6) clamp(1rem, 3vw, 3rem) var(--s7);
		width: 100%;
		max-width: 88rem;
		outline: none;
	}
	@media (max-width: 56rem) {
		.site {
			grid-template-columns: minmax(0, 1fr);
			grid-template-rows: auto 1fr;
		}
		aside {
			border-right: 0;
			border-bottom: 1px solid var(--rule);
			padding: var(--s3) var(--s4);
		}
		.top {
			display: flex;
			justify-content: space-between;
			align-items: center;
		}
		.brand {
			padding: 0;
		}
		.menu {
			display: block;
		}
		nav {
			display: none;
			position: static;
		}
		nav.open {
			display: flex;
		}
		main {
			padding-top: var(--s5);
		}
	}
	@media print {
		aside {
			display: none;
		}
		.site {
			display: block;
		}
	}
</style>
