export type UserRole = 'customer' | 'architect' | 'contractor' | 'provider' | 'admin';

export type AccountStatus = 'active' | 'pending' | 'rejected' | 'suspended';

export type ProviderCategory =
  | 'civil_engineer'
  | 'structural_engineer'
  | 'electrical_engineer'
  | 'interior_designer'
  | 'material_supplier'
  | 'other';

export interface User {
  id: string;
  name: string;
  email: string;
  phone: string;
  role: UserRole;
  status: AccountStatus;
  city?: string;
  firmName?: string;
  pcatpNumber?: string;
  providerCategory?: ProviderCategory;
  verified?: boolean;
  rejectionReason?: string;
  scopes?: string[];
  /** the account's email address is confirmed (needed before any payment) */
  emailVerified?: boolean;
  /** this session passed a two-step sign-in code */
  twoFactorSession?: boolean;
  createdAt: string;
}
