import type { SectorKey } from './types.ts';

/** Names as in core.sectors, in the same order. */
export const SECTOR_LABEL: Record<SectorKey, string> = {
	health: 'Health',
	education: 'Education',
	social_services_and_housing: 'Social services and housing',
	transportation_and_infrastructure: 'Transportation and infrastructure',
	public_safety_and_justice: 'Public safety and justice',
	defence: 'Defence',
	environment: 'Environment',
	economy_and_jobs: 'Economy and jobs',
	culture_and_recreation: 'Culture and recreation',
	general_government: 'General government',
	debt_charges: 'Debt charges',
	other: 'Other'
};
