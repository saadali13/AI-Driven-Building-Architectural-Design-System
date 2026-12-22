import type { UserPlan } from './authService';
import { createContext } from 'react';
import { User } from '../types';
import { SignUpInput } from './authService';

export interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  authReady: boolean;
  designsToday?: number;
  dailyLimit?: number;
  /** plan and what it unlocks (DXF, clean PDF, Pro badge) */
  plan?: UserPlan;
  login: (email: string, password: string) => Promise<User>;
  signup: (input: SignUpInput) => Promise<User>;
  refreshMe: () => Promise<void>;
  logout: () => Promise<void>;
  /** second step of a two-step sign-in (after login() threw TwoFactorRequiredError) */
  verifyTwoFactor: (challenge: string, code: string) => Promise<User>;
  /** end every session of this account on every device */
  logoutEverywhere: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined);
