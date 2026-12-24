import { browser } from '$app/env';
import { CHART_TOKENS } from './palette.ts';

export type ThemeChoice = 'system' | 'light' | 'dark';

/** Colours resolved from the CSS tokens, for canvas-drawn charts and maps. */
export interface ChartTheme {
	plane: string;
	surface: string;
	surface2: string;
	ink: string;
	ink2: string;
	rule: string;
	axis: string;
	/** By token name, e.g. colors['cat-1']. Ask palette.ts which token a thing wears. */
	colors: Record<string, string>;
	font: string;
}

class Theme {
	choice = $state<ThemeChoice>('system');
	/** Goes up whenever the resolved colours may have changed. */
	version = $state(0);

	constructor() {
		if (!browser) return;
		const saved = document.documentElement.dataset.theme;
		if (saved === 'light' || saved === 'dark') this.choice = saved;
		matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => this.version++);
	}

	set(choice: ThemeChoice) {
		this.choice = choice;
		if (choice === 'system') delete document.documentElement.dataset.theme;
		else document.documentElement.dataset.theme = choice;
		try {
			if (choice === 'system') localStorage.removeItem('theme');
			else localStorage.setItem('theme', choice);
		} catch {
			/* storage unavailable: the choice lasts for this visit only */
		}
		this.version++;
	}
}

export const theme = new Theme();

/** Browser only. Resolves light-dark() tokens to plain rgb() strings. */
export function readChartTheme(): ChartTheme {
	const probe = document.createElement('span');
	probe.hidden = true;
	document.body.append(probe);
	const read = (token: string) => {
		probe.style.color = `var(--${token})`;
		return getComputedStyle(probe).color;
	};
	const resolved: ChartTheme = {
		plane: read('plane'),
		surface: read('surface'),
		surface2: read('surface-2'),
		ink: read('ink'),
		ink2: read('ink-2'),
		rule: read('rule'),
		axis: read('axis'),
		colors: Object.fromEntries(CHART_TOKENS.map((name) => [name, read(name)])),
		font: getComputedStyle(document.body).fontFamily
	};
	probe.remove();
	return resolved;
}
