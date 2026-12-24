import { defineParams } from '@sveltejs/kit/params';
import { LEVEL_KEYS } from '#lib/data/levels.ts';

export const params = defineParams({
	/** /federal, /ontario, /toronto and any government added to LEVELS. */
	level: (param) => LEVEL_KEYS.find((level) => level === param)
});
