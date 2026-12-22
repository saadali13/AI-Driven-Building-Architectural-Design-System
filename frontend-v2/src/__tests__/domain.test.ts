import { describe, it, expect } from 'vitest';
import {
  PERMISSIONS,
  hasPermission,
  hasAllPermissions,
  getRoleHomeRoute,
} from '../auth/permissions';
import { getAllowedTransitions, getNextAction } from '../domain/projectStatus';
import {
  DEFAULT_MARLA_SQFT,
  getMarlaSqFt,
  sqFtToMarla,
  decimalFeetToFtIn,
  ftInToDecimalFeet,
} from '../domain/units';
import { formatPKRFull, formatPKRShort, formatPKRWithUnit } from '../domain/currency';

describe('permissions', () => {
  it('maps each of the 5 roles to its own home route', () => {
    expect(getRoleHomeRoute('customer')).toBe('/app/homeowner');
    expect(getRoleHomeRoute('architect')).toBe('/app/architect');
    expect(getRoleHomeRoute('contractor')).toBe('/app/contractor');
    expect(getRoleHomeRoute('provider')).toBe('/app/provider');
    expect(getRoleHomeRoute('admin')).toBe('/app/admin');
  });

  it('never grants provider admin or architect approval permissions', () => {
    expect(hasPermission('provider', PERMISSIONS.USERS_MANAGE)).toBe(false);
    expect(hasPermission('provider', PERMISSIONS.DESIGN_APPROVE)).toBe(false);
    expect(hasPermission('provider', PERMISSIONS.MARKETPLACE_LIST_SERVICES)).toBe(true);
  });

  it('grants admin governance permissions and architect review permissions', () => {
    expect(hasAllPermissions('admin', [PERMISSIONS.USERS_MANAGE, PERMISSIONS.AUDIT_VIEW])).toBe(true);
    expect(hasPermission('architect', PERMISSIONS.DESIGN_APPROVE)).toBe(true);
    expect(hasPermission('contractor', PERMISSIONS.BOQ_GENERATE)).toBe(true);
    expect(hasPermission('contractor', PERMISSIONS.DESIGN_APPROVE)).toBe(false);
  });
});

describe('projectStatus', () => {
  it('enforces role-specific transitions and next actions', () => {
    expect(getAllowedTransitions('brief_ready', 'customer')).toContain('brief_approved');
    expect(getAllowedTransitions('under_architect_review', 'architect')).toContain('approved');
    expect(getAllowedTransitions('under_architect_review', 'customer')).toEqual([]);
    expect(getNextAction('brief_ready', 'customer')).toContain('Review');
  });
});

describe('units', () => {
  it('converts decimal feet to ft-in and back', () => {
    expect(decimalFeetToFtIn(25.5)).toBe(`25' 6"`);
    expect(decimalFeetToFtIn(11.99)).toBe(`12' 0"`);
    expect(ftInToDecimalFeet(35, 6)).toBe(35.5);
  });

  it('uses authority-aware Marla sq ft with 225 default', () => {
    expect(DEFAULT_MARLA_SQFT).toBe(225);
    expect(getMarlaSqFt()).toBe(225);
    expect(getMarlaSqFt('DHA Lahore')).toBe(225);
    expect(getMarlaSqFt('CDA Islamabad')).toBe(272.25);
    expect(sqFtToMarla(1125, 'DHA')).toBe(5);
  });
});

describe('currency (PKR)', () => {
  it('formats South Asian lakh and crore groupings', () => {
    expect(formatPKRFull(4500000)).toBe('Rs 45,00,000');
    expect(formatPKRShort(4500000)).toBe('Rs 45.00 lakh');
    expect(formatPKRShort(12000000)).toBe('Rs 1.20 crore');
    expect(formatPKRWithUnit(6946410)).toBe('Rs 69,46,410 (69.46 lakh)');
  });
});
