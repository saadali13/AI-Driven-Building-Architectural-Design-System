export interface PlotParseResult {
  ok: boolean;
  widthFt?: number;
  lengthFt?: number;
  areaSqFt?: number;
  marla?: number;
  summary?: string;
  normalized?: string;
  error?: string;
}

const STANDARD_MARLA_PRESETS: Array<{ marla: number; w: number; l: number }> = [
  { marla: 3, w: 20, l: 35 },
  { marla: 5, w: 25, l: 45 },
  { marla: 7, w: 30, l: 55 },
  { marla: 8, w: 30, l: 60 },
  { marla: 10, w: 35, l: 65 },
  { marla: 12, w: 40, l: 68 },
  { marla: 15, w: 45, l: 75 },
  { marla: 20, w: 50, l: 90 },
  { marla: 40, w: 80, l: 120 },
];

const SQFT_PER_MARLA = 225;

function formatMarlaSummary(areaSqFt: number): { marla: number; label: string } {
  const rawMarla = areaSqFt / SQFT_PER_MARLA;
  const rounded = Math.round(rawMarla * 10) / 10;
  const nearestInt = Math.round(rawMarla);
  const displayMarla = Math.abs(rawMarla - nearestInt) < 0.15 ? nearestInt : rounded;

  if (Math.abs(rawMarla - 20) < 0.5) {
    return { marla: 20, label: 'about 1 kanal (20 marla)' };
  }
  if (Math.abs(rawMarla - 40) < 0.8) {
    return { marla: 40, label: 'about 2 kanal (40 marla)' };
  }
  return { marla: displayMarla, label: `about ${displayMarla} marla` };
}

function fmtDim(n: number): string {
  return Number.isInteger(n) ? String(n) : String(Math.round(n * 10) / 10);
}

/**
 * Postel's Law plot size parser.
 * Accepts "40x68", "40 x 68", "40'x68'", "40×68", "40 by 68", "12 marla", "1 kanal", etc.
 */
export function parsePlotInput(raw: string): PlotParseResult {
  const trimmed = raw.trim();
  if (!trimmed) {
    return {
      ok: false,
      error: 'Enter a plot size such as "40x68", "10 marla", or "1 kanal".',
    };
  }

  // 1. Check "N marla" or "N kanal"
  const unitMatch = trimmed
    .toLowerCase()
    .match(/^(\d+(?:\.\d+)?)\s*(marlas?|kanals?)$/);
  if (unitMatch) {
    const qty = parseFloat(unitMatch[1]);
    const unit = unitMatch[2].startsWith('kanal') ? 'kanal' : 'marla';
    if (!Number.isFinite(qty) || qty <= 0) {
      return {
        ok: false,
        error: `Plot size "${trimmed}" must be greater than zero (for example "10 marla" or "1 kanal").`,
      };
    }
    const marla = unit === 'kanal' ? qty * 20 : qty;
    const preset = STANDARD_MARLA_PRESETS.find((p) => Math.abs(p.marla - marla) < 0.01);
    let w: number;
    let l: number;
    if (preset) {
      w = preset.w;
      l = preset.l;
    } else {
      const area = marla * SQFT_PER_MARLA;
      // Use typical 1 : 1.8 residential aspect ratio rounded to nearest integer ft
      w = Math.max(12, Math.round(Math.sqrt(area / 1.8)));
      l = Math.max(18, Math.round(area / w));
    }
    const areaSqFt = Math.round(w * l);
    const marlaLabel =
      unit === 'kanal'
        ? `${fmtDim(qty)} kanal (${fmtDim(marla)} marla)`
        : `${fmtDim(marla)} marla`;
    return {
      ok: true,
      widthFt: w,
      lengthFt: l,
      areaSqFt,
      marla,
      normalized: `${fmtDim(w)}x${fmtDim(l)}`,
      summary: `${fmtDim(w)} ft x ${fmtDim(l)} ft, about ${marlaLabel}`,
    };
  }

  // 2. Check dimension pairs: "40x68", "40'x68'", "40×68", "40 by 68", "40ft x 68ft"
  const cleaned = trimmed
    .toLowerCase()
    .replace(/['’′"“”″]/g, '')
    .replace(/\b(?:feet|foot|ft)\b/g, '')
    .replace(/\s+/g, ' ')
    .trim();

  const dimMatch = cleaned.match(
    /^(-?\d+(?:\.\d+)?)\s*(?:x|×|\*|by)\s*(-?\d+(?:\.\d+)?)$/,
  );
  if (dimMatch) {
    const w = parseFloat(dimMatch[1]);
    const l = parseFloat(dimMatch[2]);
    if (!Number.isFinite(w) || !Number.isFinite(l) || w <= 0 || l <= 0) {
      return {
        ok: false,
        error: `Read "${trimmed}" as ${dimMatch[1]} by ${dimMatch[2]}, but both width and length must be positive numbers in feet (for example "40x68").`,
      };
    }
    if (w < 10 || l < 10) {
      return {
        ok: false,
        error: `Read "${trimmed}" as ${fmtDim(w)} ft x ${fmtDim(l)} ft, which is smaller than a 10 ft residential plot. Enter dimensions in feet like "35x65".`,
      };
    }
    const areaSqFt = Math.round(w * l);
    const { marla, label } = formatMarlaSummary(areaSqFt);
    return {
      ok: true,
      widthFt: w,
      lengthFt: l,
      areaSqFt,
      marla,
      normalized: `${fmtDim(w)}x${fmtDim(l)}`,
      summary: `${fmtDim(w)} ft x ${fmtDim(l)} ft, ${label}`,
    };
  }

  return {
    ok: false,
    error: `Could not understand plot size "${trimmed}". Enter width x length in feet (like "40x68" or "40 by 68") or a preset like "12 marla" or "1 kanal".`,
  };
}

export interface NormalizeResult {
  ok: boolean;
  value?: string;
  display?: string;
  error?: string;
}

/**
 * Normalizes Pakistani phone numbers (+92, 0092, 03xx, 3xx with spaces/dashes).
 * Canonical output: "+92 3XX XXXXXXX"
 */
export function normalizePhone(raw: string): NormalizeResult {
  const trimmed = raw.trim();
  if (!trimmed) {
    return {
      ok: false,
      error: 'Enter a phone number such as "0300 1234567" or "+92 300 1234567".',
    };
  }

  const digits = trimmed.replace(/[^\d+]/g, '');
  let national = '';

  if (digits.startsWith('+92')) {
    national = digits.slice(3);
  } else if (digits.startsWith('0092')) {
    national = digits.slice(4);
  } else if (digits.startsWith('92') && digits.length >= 12) {
    national = digits.slice(2);
  } else if (digits.startsWith('0')) {
    national = digits.slice(1);
  } else {
    national = digits;
  }

  // Strip any stray '+' inside national part
  national = national.replace(/\+/g, '');

  if (national.length !== 10 || !national.startsWith('3')) {
    const count = national.length;
    return {
      ok: false,
      error: `Read "${trimmed}" as ${count} local digits ("${national || '...'}"). Pakistani mobile numbers need 10 digits after 0 or +92 starting with 3 (e.g. "0300-1234567" or "+92 300 1234567").`,
    };
  }

  const formatted = `+92 ${national.slice(0, 3)} ${national.slice(3)}`;
  return {
    ok: true,
    value: `+92${national}`,
    display: formatted,
  };
}

/**
 * Normalizes Pakistani CNIC (13 digits, with or without dashes/spaces) -> "XXXXX-XXXXXXX-X".
 */
export function normalizeCnic(raw: string): NormalizeResult {
  const trimmed = raw.trim();
  if (!trimmed) {
    return {
      ok: false,
      error: 'Enter a 13-digit CNIC such as "35202-1234567-1" or "3520212345671".',
    };
  }

  const digits = trimmed.replace(/\D/g, '');
  if (digits.length !== 13) {
    return {
      ok: false,
      error: `Read ${digits.length} digits from "${trimmed}". A Pakistani CNIC must have 13 digits (for example "35202-1234567-1" or "3520212345671").`,
    };
  }

  const formatted = `${digits.slice(0, 5)}-${digits.slice(5, 12)}-${digits.slice(12)}`;
  return {
    ok: true,
    value: formatted,
    display: formatted,
  };
}

export interface PkrParseResult {
  ok: boolean;
  amount?: number;
  formatted?: string;
  error?: string;
}

/**
 * Parses PKR amounts with commas, "Rs"/"PKR" prefixes, or "lakh"/"crore"/"k"/"m" words.
 */
export function parsePkrAmount(raw: string): PkrParseResult {
  const trimmed = raw.trim();
  if (!trimmed) {
    return {
      ok: false,
      error: 'Enter an amount in PKR, such as "15,00,000", "8.5 lakh", or "1.2 crore".',
    };
  }

  const cleaned = trimmed
    .toLowerCase()
    .replace(/^(?:pkr|rs\.?)\s*/i, '')
    .replace(/,/g, '')
    .trim();

  const match = cleaned.match(
    /^(-?\d+(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|millions?|m|thousands?|k)?$/,
  );
  if (!match) {
    return {
      ok: false,
      error: `Could not read a PKR amount from "${trimmed}". Use numbers with commas ("1,500,000") or words like "8.5 lakh" or "1.2 crore".`,
    };
  }

  const num = parseFloat(match[1]);
  const suffix = match[2] ?? '';

  if (!Number.isFinite(num) || num < 0) {
    return {
      ok: false,
      error: `Amount "${trimmed}" cannot be negative. Enter a positive PKR amount such as "5 lakh" or "500,000".`,
    };
  }

  let multiplier = 1;
  if (suffix.startsWith('crore') || suffix === 'cr') {
    multiplier = 10_000_000;
  } else if (suffix.startsWith('lakh') || suffix.startsWith('lac')) {
    multiplier = 100_000;
  } else if (suffix === 'm' || suffix.startsWith('million')) {
    multiplier = 1_000_000;
  } else if (suffix === 'k' || suffix.startsWith('thousand')) {
    multiplier = 1_000;
  }

  const amount = Math.round(num * multiplier);
  return {
    ok: true,
    amount,
    formatted: `PKR ${amount.toLocaleString('en-US')}`,
  };
}

/**
 * Trims and lowercases an email address, returning a helpful error if malformed.
 */
export function normalizeEmail(raw: string): NormalizeResult {
  const normalized = raw.trim().toLowerCase();
  if (!normalized) {
    return {
      ok: false,
      error: 'Enter your email address (for example "name@example.com").',
    };
  }
  const atIndex = normalized.indexOf('@');
  if (atIndex <= 0) {
    return {
      ok: false,
      error: `"${normalized}" is missing an "@" and domain name (example: "name@example.com").`,
    };
  }
  const domain = normalized.slice(atIndex + 1);
  if (!domain || !domain.includes('.') || domain.startsWith('.') || domain.endsWith('.')) {
    return {
      ok: false,
      error: `The domain "${domain || '...'}" in "${normalized}" looks incomplete — include a full domain like "gmail.com".`,
    };
  }
  if (/\s/.test(normalized)) {
    return {
      ok: false,
      error: `Email "${normalized}" contains spaces. Remove any spaces inside the address.`,
    };
  }
  return {
    ok: true,
    value: normalized,
    display: normalized,
  };
}

/**
 * Trims pasted or typed text cleanly without altering inner line breaks.
 */
export function trimInput(raw: string): string {
  return raw.trim();
}
