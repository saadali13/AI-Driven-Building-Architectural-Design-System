/**
 * Unified motion tokens ordered by frequency of use:
 * - High frequency (navigation, tabs, dropdowns, table rows, filters, typing):
 *   no entrance animation; state changes <= 120 ms, ease-out, opacity/transform only.
 * - Medium frequency (dialogs, drawers, toasts, menus):
 *   180 ms ease-out in, 120 ms faster out.
 * - Rare moments (landing hero, design finished, verified badge, payment done):
 *   up to 500-600 ms, once, never blocking input.
 */

export const MOTION_EASE_OUT = [0.22, 1, 0.36, 1] as const;
export const MOTION_EASE_OUT_CSS = 'cubic-bezier(0.22, 1, 0.36, 1)';

export const MOTION_DURATIONS = {
  highMs: 120,
  mediumInMs: 180,
  mediumOutMs: 120,
  rareMs: 500,
  high: 0.12,
  mediumIn: 0.18,
  mediumOut: 0.12,
  rare: 0.5,
} as const;

export const MOTION_TRANSITIONS = {
  high: { duration: MOTION_DURATIONS.high, ease: MOTION_EASE_OUT },
  mediumIn: { duration: MOTION_DURATIONS.mediumIn, ease: MOTION_EASE_OUT },
  mediumOut: { duration: MOTION_DURATIONS.mediumOut, ease: MOTION_EASE_OUT },
  rare: { duration: MOTION_DURATIONS.rare, ease: MOTION_EASE_OUT },
} as const;
