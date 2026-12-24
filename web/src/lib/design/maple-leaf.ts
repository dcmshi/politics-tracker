/**
 * The site's maple leaf: one outline, drawn for this site, in a 100 by 100 box. The header mark,
 * the browser-tab icon and the preview image all use it. The flags are separate files, in assets/flags. It is a generic leaf, not any government's logo.
 */
const RIGHT: [number, number][] = [
	[59, 18.5],
	[68.5, 14],
	[63.5, 39.5],
	[66.5, 41],
	[79, 27.5],
	[82.5, 35],
	[95.5, 32],
	[91, 46],
	[97.5, 50],
	[75.5, 68.5],
	[78, 77.5],
	[52, 74],
	[53, 98]
];
const LEFT = RIGHT.map(([x, y]) => [100 - x, y]).reverse();
export const LEAF_PATH = `M50 1L${[...RIGHT, ...LEFT].map((p) => p.join(' ')).join('L')}Z`;

/** Canadian red, as in the --flag-red token, for the one place CSS cannot reach: the tab icon. */
export const FLAG_RED = '#d52b1e';
