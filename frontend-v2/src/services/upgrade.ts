/** A feature needs a paid plan: the server answered 402. The API layer announces it; UpgradePrompt shows it. */
export const UPGRADE_EVENT = 'archicraft:upgrade-required';

export interface UpgradeDetail {
  message: string;
  feature?: string;
}

export class UpgradeRequiredError extends Error {
  feature?: string;
  constructor(message: string, feature?: string) {
    super(message);
    this.name = 'UpgradeRequiredError';
    this.feature = feature;
  }
}

export const isUpgradeError = (e: unknown): boolean =>
  Boolean(e) && (e as { name?: string }).name === 'UpgradeRequiredError';

export function announceUpgrade(detail: UpgradeDetail): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent<UpgradeDetail>(UPGRADE_EVENT, { detail }));
  }
}
