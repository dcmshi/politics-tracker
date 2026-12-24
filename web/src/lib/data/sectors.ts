import type { SectorKey } from './types.ts';

export const SECTOR_LABEL: Record<SectorKey, string> = {
	health: 'Health',
	education: 'Education',
	social_protection: 'Social protection',
	economic_affairs: 'Economy and transport',
	general_public_services: 'General government and debt interest',
	public_order_safety: 'Public order and safety',
	defence: 'Defence',
	housing_community: 'Housing and community',
	environment: 'Environment',
	recreation_culture: 'Recreation and culture',
	other: 'Not classified'
};
