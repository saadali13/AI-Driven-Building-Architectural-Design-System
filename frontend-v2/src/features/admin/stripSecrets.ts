const SECRET_KEY_RE = /hash|token|secret|password|api_key|database_url|service_role/i;

/**
 * Recursively strips any object keys that match sensitive secret patterns
 * before admin API responses are stored or rendered in the UI.
 */
export function stripSecrets<T>(value: T): T {
  if (value === null || value === undefined || typeof value !== 'object') {
    return value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => stripSecrets(item)) as unknown as T;
  }
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
    if (SECRET_KEY_RE.test(k)) continue;
    out[k] = stripSecrets(v);
  }
  return out as T;
}
