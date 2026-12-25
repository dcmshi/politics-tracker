import type { Attachment } from 'svelte/attachments';

const STEP: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

/**
 * One tab stop for a chart drawn in HTML: Tab reaches the newest mark, the arrow keys move along the
 * marks, and each shows its hover text while it has the focus. A mark is anything with data-tip.
 */
export const roving: Attachment<HTMLElement> = (node) => {
	const marks = () => [...node.querySelectorAll<HTMLElement>('[data-tip]')];
	const move = (event: KeyboardEvent) => {
		const list = marks();
		const at = list.indexOf(event.target as HTMLElement);
		const to = event.key === 'Home' ? 0 : event.key === 'End' ? list.length - 1 : at + (STEP[event.key] ?? 0);
		if (at < 0 || to === at || !list[to]) return;
		event.preventDefault();
		list[at].tabIndex = -1;
		list[to].tabIndex = 0;
		list[to].focus();
	};
	node.addEventListener('keydown', move);
	return () => node.removeEventListener('keydown', move);
};
