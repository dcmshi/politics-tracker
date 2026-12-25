/** Opens the site-wide search from anywhere: the menu, a way in, or a box that found nothing. */
class SearchBox {
	/** The words to start with; null while it is closed. */
	asked = $state<string | null>(null);
	open(text = '') {
		this.asked = text;
	}
	close() {
		this.asked = null;
	}
}
export const searchBox = new SearchBox();
