/** Turn snake_case or kebab-case backend identifiers into readable labels (e.g. "grey_structure" -> "Grey structure"). */
export function formatLabel(value?: string | null, fallback = ''): string {
  const raw = String(value ?? '').trim();
  if (!raw) return fallback;
  const spaced = raw.replace(/[_-]+/g, ' ').replace(/\s+/g, ' ').trim();
  if (!spaced) return fallback;
  return spaced.charAt(0).toUpperCase() + spaced.slice(1).toLowerCase();
}
