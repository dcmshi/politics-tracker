/** Runs `start` once, when the element comes near the screen. Large libraries load this way. Returns a cancel function. */
export function whenNear(element: Element, start: () => void): () => void {
	const observer = new IntersectionObserver(
		([entry]) => {
			if (!entry.isIntersecting) return;
			observer.disconnect();
			start();
		},
		{ rootMargin: '400px' }
	);
	observer.observe(element);
	return () => observer.disconnect();
}
