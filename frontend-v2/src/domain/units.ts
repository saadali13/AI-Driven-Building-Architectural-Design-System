export const DEFAULT_MARLA_SQFT = 225;

/**
 * Authority / Society marla conversion table (sq ft per Marla).
 * Configurable per authority; defaults to 225 sq ft when unspecified.
 */
export const SOCIETY_MARLA_SQFT: Record<string, number> = {
  CDA: 272.25,
  DHA: 225,
  LDA: 225,
  RDA: 225,
  Bahria: 225,
  SBCA: 272.25,
};

export function getMarlaSqFt(authorityOrSociety?: string): number {
  if (!authorityOrSociety) return DEFAULT_MARLA_SQFT;
  const key = Object.keys(SOCIETY_MARLA_SQFT).find((k) =>
    authorityOrSociety.toUpperCase().includes(k.toUpperCase())
  );
  return key ? SOCIETY_MARLA_SQFT[key] : DEFAULT_MARLA_SQFT;
}

export function sqFtToMarla(sqFt: number, authorityOrSociety?: string): number {
  const factor = getMarlaSqFt(authorityOrSociety);
  return Number((sqFt / factor).toFixed(2));
}

export function marlaToSqFt(marla: number, authorityOrSociety?: string): number {
  return Math.round(marla * getMarlaSqFt(authorityOrSociety));
}

export function decimalFeetToFtIn(feetDecimal: number): string {
  const negative = feetDecimal < 0;
  const abs = Math.abs(feetDecimal);
  let feet = Math.floor(abs);
  let inches = Math.round((abs - feet) * 12);
  if (inches === 12) {
    feet += 1;
    inches = 0;
  }
  return `${negative ? '-' : ''}${feet}' ${inches}"`;
}

export function ftInToDecimalFeet(feet: number, inches = 0): number {
  return Number((feet + inches / 12).toFixed(4));
}

export function formatDimensionsFtIn(widthFt: number, lengthFt: number): string {
  return `${decimalFeetToFtIn(widthFt)} × ${decimalFeetToFtIn(lengthFt)}`;
}

export interface PlotPresetSpec {
  id: '3_marla' | '5_marla' | '7_marla' | '10_marla' | '1_kanal';
  label: string;
  widthFt: number;
  lengthFt: number;
}

export const REFERENCE_PLOT_PRESETS: PlotPresetSpec[] = [
  { id: '3_marla', label: '3 Marla', widthFt: 20, lengthFt: 30 },
  { id: '5_marla', label: '5 Marla', widthFt: 25, lengthFt: 45 },
  { id: '7_marla', label: '7 Marla', widthFt: 30, lengthFt: 52.5 },
  { id: '10_marla', label: '10 Marla', widthFt: 35, lengthFt: 65 },
  { id: '1_kanal', label: '1 Kanal', widthFt: 50, lengthFt: 90 },
];
