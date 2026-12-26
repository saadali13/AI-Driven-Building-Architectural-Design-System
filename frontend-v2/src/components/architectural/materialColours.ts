/**
 * Real building-material colours for the 3D viewer (same table as generation/material_colours.py).
 * The style recipes name web colours (amber #B45309, navy #0F172A ...); on a whole wall those look like plastic.
 * This maps each one to the material it stands for: teak, clay tile, charcoal aluminium, off-white plaster.
 */
const NATURAL: Record<string, string> = {
  '#B45309': '#9A6A43', '#D97706': '#B5895C', '#92400E': '#7F5838', '#78350F': '#6B4A33',
  '#451A03': '#403026', '#F59E0B': '#C7A474', '#7C2D12': '#6F4636', '#C2410C': '#A4593D',
  '#EA580C': '#B26A4A', '#9A3412': '#8E4E38', '#B4532A': '#A25A3E', '#991B1B': '#945A47',
  '#B91C1C': '#9D5F4B', '#7F1D1D': '#824E3F', '#9A3F25': '#955643', '#450A0A': '#4C332C',
  '#FEF3C7': '#EEE5D3', '#FDE68A': '#EADFC8', '#FEF9C3': '#F0E9DB', '#F5D894': '#EEE4D0', '#FEF08A': '#EEE5D2',
  '#FFFBEB': '#F3EDE1', '#E8CCC2': '#DCD0C4', '#FAF5FF': '#F2EFE9', '#F3E8FF': '#E9E4DB',
  '#F8FAFC': '#F4F3EF', '#FFFFFF': '#F7F6F2', '#F1F5F9': '#EBEBE7', '#E2E8F0': '#DCDCD8',
  '#CBD5E1': '#C8C9C6', '#0F172A': '#26292D', '#111827': '#27292C', '#1E293B': '#363B40',
  '#1F2937': '#34383C', '#334155': '#4B5055', '#374151': '#4A4E52', '#64748B': '#7A7E80',
  '#94A3B8': '#9CA0A0', '#9CA3AF': '#A39E94', '#78716C': '#857C72', '#8B5A2B': '#7C5B40',
  '#BAE6FD': '#A9C2CC', '#93C5FD': '#9DB9C6', '#BFDBFE': '#A9C0CB', '#E0F2FE': '#C3D3D9',
  '#CFFAFE': '#B9D0D4', '#0369A1': '#3E6A86', '#1D4ED8': '#40618F', '#1E40AF': '#3B5880',
  '#1E3A8A': '#364F74', '#FCD34D': '#F3D796',
};

const toRgb = (hex: string): [number, number, number] => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as [number, number, number];
const toHex = (rgb: number[]) =>
  `#${rgb.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('')}`.toUpperCase();

export function natural(c: string): string {
  if (!/^#[0-9a-f]{6}$/i.test(c || '')) return c;
  const hit = NATURAL[c.toUpperCase()];
  if (hit) return hit;
  const rgb = toRgb(c);
  const max = Math.max(...rgb), min = Math.min(...rgb), chroma = (max - min) / 255;
  const lum = (max + min) / 510;
  if (lum > 0.72 && chroma > 0.1 && rgb[0] >= rgb[1] && rgb[1] > rgb[2] && (rgb[1] - rgb[2]) / (max - min) > 0.48) {
    const s = 0.095 / chroma, lo = (max + min) / 2 - ((max - min) / 2) * s, hi = (max + min) / 2 + ((max - min) / 2) * s;
    return toHex([hi, lo + (hi - lo) * 0.63, lo]); // pale yellow wash -> cream limewash
  }
  if (lum > 0.55 && chroma > 0.17 && rgb[0] >= rgb[1] && rgb[1] > rgb[2] && (rgb[1] - rgb[2]) / (max - min) > 0.48) {
    const s = 0.16 / chroma, lo = (max + min) / 2 - ((max - min) / 2) * s, hi = (max + min) / 2 + ((max - min) / 2) * s;
    return toHex([hi, lo + (hi - lo) * 0.63, lo]); // ochre on a wall -> sand render
  }
  if (chroma <= 0.34) return c;
  const mid = (max + min) / 2, k = 0.34 / chroma; // same lightness, calmer
  return toHex(rgb.map((v) => mid + (v - mid) * k));
}

const blend = (c: string, target: number[], keep: number) =>
  toHex(toRgb(/^#[0-9a-f]{6}$/i.test(natural(c)) ? natural(c) : '#A06040').map((v, i) => v * keep + target[i] * (1 - keep)));

/** Fired-clay red for roof tiles, keeping a little of the style's own shade. */
export const clay = (c: string) => blend(c, [158, 90, 64], 0.3);
/** Fair-faced brick, whatever amber or red the style names. */
export const brickColour = (c: string) => blend(c, [166, 102, 80], 0.35);
