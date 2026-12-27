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
  PDA: 272.25,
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
  id: string;
  label: string;
  marla: number;
  widthFt: number;
  lengthFt: number;
}

/**
 * The one list of plot sizes. Every picker, form, filter and page reads it, and the server reads "10 marla" as the same
 * feet (generation/brief_parser.py, _STANDARD_PLOT_PRESETS; tests/test_bug_report_dec27.py compares the two).
 */
export const REFERENCE_PLOT_PRESETS: PlotPresetSpec[] = [
  { id: '3_marla', label: '3 Marla', marla: 3, widthFt: 20, lengthFt: 35 },
  { id: '5_marla', label: '5 Marla', marla: 5, widthFt: 25, lengthFt: 45 },
  { id: '7_marla', label: '7 Marla', marla: 7, widthFt: 30, lengthFt: 55 },
  { id: '8_marla', label: '8 Marla', marla: 8, widthFt: 30, lengthFt: 60 },
  { id: '10_marla', label: '10 Marla', marla: 10, widthFt: 35, lengthFt: 65 },
  { id: '12_marla', label: '12 Marla', marla: 12, widthFt: 40, lengthFt: 68 },
  { id: '1_kanal', label: '1 Kanal', marla: 20, widthFt: 50, lengthFt: 90 },
  { id: '2_kanal', label: '2 Kanal', marla: 40, widthFt: 75, lengthFt: 120 },
];

/** The standard size a plot belongs to, by area: a 33x68 plot is filed with the 10 marla ones. */
export function nearestPreset(widthFt?: number, lengthFt?: number): PlotPresetSpec | null {
  if (!widthFt || !lengthFt) return null;
  const marla = sqFtToMarla(widthFt * lengthFt);
  return REFERENCE_PLOT_PRESETS.reduce((a, b) => (Math.abs(Math.log(b.marla / marla)) < Math.abs(Math.log(a.marla / marla)) ? b : a));
}
