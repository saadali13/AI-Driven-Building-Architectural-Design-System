/**
 * Format PKR using South Asian (en-IN / Pakistani) comma grouping plus lakh/crore summary.
 */
export function formatPKRFull(amount: number): string {
  if (!Number.isFinite(amount)) return 'Rs 0';
  const rounded = Math.round(amount);
  return `Rs ${rounded.toLocaleString('en-IN')}`;
}

export function formatPKRShort(amount: number): string {
  if (!Number.isFinite(amount)) return 'Rs 0';
  const abs = Math.abs(amount);
  const sign = amount < 0 ? '-' : '';
  if (abs >= 1e7) {
    return `${sign}Rs ${(abs / 1e7).toFixed(2)} crore`;
  }
  if (abs >= 1e5) {
    return `${sign}Rs ${(abs / 1e5).toFixed(2)} lakh`;
  }
  return `${sign}Rs ${Math.round(abs).toLocaleString('en-IN')}`;
}

export function formatPKRWithUnit(amount: number): string {
  if (!Number.isFinite(amount)) return 'Rs 0';
  const full = formatPKRFull(amount);
  const abs = Math.abs(amount);
  if (abs >= 1e5) {
    const unit = abs >= 1e7 ? `${(abs / 1e7).toFixed(2)} crore` : `${(abs / 1e5).toFixed(2)} lakh`;
    return `${full} (${unit})`;
  }
  return full;
}

export function formatPKRCurrency(amount: number): string {
  if (!Number.isFinite(amount)) return 'PKR 0';
  const rounded = Math.round(amount);
  const full = `PKR ${rounded.toLocaleString('en-IN')}`;
  const abs = Math.abs(rounded);
  if (abs >= 1e5) {
    const unit = abs >= 1e7 ? `${(abs / 1e7).toFixed(2)} crore` : `${(abs / 1e5).toFixed(2)} lakh`;
    return `${full} (${unit})`;
  }
  return full;
}
