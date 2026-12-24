import type { ProcurementMethod } from './types.ts';

/** How a contract was awarded, as shown in every list of contracts. */
export const METHOD_LABEL: Record<ProcurementMethod, string> = {
	competitive: 'Competitive',
	advance_notice: 'After an advance notice',
	non_competitive: 'Without competition',
	unknown: 'Not stated'
};
