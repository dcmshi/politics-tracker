import process from 'node:process';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

/**
 * BASE_PATH is the folder the site is served from, e.g. "politics-tracker" for
 * https://<user>.github.io/politics-tracker/. Slashes at either end are optional
 * (leave them off in Git Bash, which rewrites arguments that start with "/").
 * It applies to `build` and `preview`; the dev server always runs at "/".
 */
function basePath(): '' | `/${string}` {
	if (process.argv.includes('dev')) return '';
	const trimmed = (process.env.BASE_PATH ?? '').replace(/^\/+|\/+$/g, '');
	if (trimmed.includes(':')) {
		throw new Error(
			`BASE_PATH looks like a file path ("${trimmed}"). Git Bash rewrites values that start with "/"; use BASE_PATH=politics-tracker instead.`
		);
	}
	return trimmed ? `/${trimmed}` : '';
}

export default defineConfig({
	plugins: [
		sveltekit({
			compilerOptions: {
				// Runes mode for the project, but not for libraries.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			adapter: adapter({ fallback: '404.html' }),
			paths: { base: basePath() }
		})
	],
	build: {
		// MapLibre and ECharts are large, but each loads only when a map or chart is on the page.
		chunkSizeWarningLimit: 1200
	}
});
