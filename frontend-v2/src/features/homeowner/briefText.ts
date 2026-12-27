/**
 * The written brief is the only source of truth on the New Design page. The pickers (plot, rooms, style) do not keep
 * their own copy: they read their state from the text and change the matching words in it, so what the person sees in
 * the box is always exactly what the engine gets.
 */

import { REFERENCE_PLOT_PRESETS } from '../../domain/units';

export interface PlotChoice {
  id: string;
  label: string;
  w: number;
  l: number;
}

export const PLOTS: PlotChoice[] = REFERENCE_PLOT_PRESETS.map((p) => ({ id: p.id, label: p.label, w: p.widthFt, l: p.lengthFt }));

export interface StyleChoice {
  id: string;
  label: string;
  phrase: string;
  image: string;
  re: RegExp;
}

/** Order matters: the first match wins, so the specific names come before the general ones. */
export const STYLES: StyleChoice[] = [
  { id: 'minimal', label: 'Minimal white', phrase: 'modern minimal white style', image: '/styles/minimal.webp', re: /\b(?:modern\s+)?minimal(?:ist)?(?:\s+white)?(?:\s+style)?\b/i },
  { id: 'stonewood', label: 'Stone and wood', phrase: 'modern stone and wood style', image: '/styles/stonewood.webp', re: /\b(?:modern\s+)?stone\s*(?:and|&)\s*wood(?:\s+style)?\b/i },
  { id: 'tropical', label: 'Tropical modern', phrase: 'tropical modern style', image: '/styles/tropical.webp', re: /\btropical(?:\s+modern)?(?:\s+style)?\b/i },
  { id: 'mediterranean', label: 'Mediterranean', phrase: 'Spanish Mediterranean style', image: '/styles/mediterranean.webp', re: /\b(?:spanish\s+)?mediterranean(?:\s+style)?\b/i },
  { id: 'spanish', label: 'Spanish villa', phrase: 'Spanish villa style', image: '/styles/spanish.webp', re: /\bspanish(?:\s+(?:villa|revival))?(?:\s+style)?\b/i },
  { id: 'brick', label: 'Exposed brick', phrase: 'exposed brick style', image: '/styles/brick.webp', re: /\b(?:exposed\s+|traditional\s+)?brick(?:\s+(?:industrial|vernacular))?(?:\s+style)?\b/i },
  { id: 'classic', label: 'Pakistani classic', phrase: 'Pakistani classic style', image: '/styles/classic.webp', re: /\b(?:pakistani\s+)?classic(?:al)?(?:\s+style)?\b/i },
  { id: 'boxframe', label: 'Modern box frame', phrase: 'modern box frame style', image: '/styles/boxframe.webp', re: /\b(?:modern|contemporary)(?:\s+(?:box[\s-]*frame|contemporary))?(?:\s+style)?\b/i },
];

export interface RoomChoice {
  id: string;
  label: string;
  phrase: string;
  re: RegExp;
}

export const ROOMS: RoomChoice[] = [
  { id: 'drawing', label: 'Drawing room', phrase: 'drawing room', re: /\b(?:separate\s+)?(?:guest\s+)?drawing(?:\s+room)?\b/i },
  { id: 'dining', label: 'Dining', phrase: 'dining room', re: /\bdining(?:\s+room)?\b/i },
  { id: 'lounge', label: 'TV lounge', phrase: 'TV lounge', re: /\b(?:tv\s+|family\s+)?lounge\b/i },
  { id: 'kitchen', label: 'Kitchen', phrase: 'kitchen', re: /\b(?:double\s+|dirty\s+|open\s+)?kitchen\b/i },
  { id: 'attached', label: 'Attached baths', phrase: 'attached baths', re: /\b(?:with\s+)?attached\s+(?:bath(?:room)?s?|washrooms?)\b/i },
  { id: 'lawn', label: 'Front lawn', phrase: 'front lawn', re: /\b(?:front\s+)?lawn\b/i },
  { id: 'servant', label: 'Servant quarter', phrase: 'servant quarter', re: /\bservant(?:'?s)?(?:\s+(?:quarters?|room))?\b/i },
  { id: 'study', label: 'Study', phrase: 'study room', re: /\b(?:study(?:\s+room)?|home\s+office)\b/i },
  { id: 'prayer', label: 'Prayer room', phrase: 'prayer room', re: /\bprayer(?:\s+(?:room|area))?\b/i },
  { id: 'store', label: 'Store', phrase: 'store room', re: /\bstore(?:\s*room)?\b/i },
];

export interface CityChoice {
  id: string;
  label: string;
  phrase: string;
  re: RegExp;
  /** still understood when a person writes it, but not offered: it does not say which city's rules apply */
  hidden?: boolean;
}

/** The one list of authorities: the brief page, the review page and the guided form all offer exactly these. */
export const CITIES: CityChoice[] = [
  { id: 'dha-isb', label: 'DHA Islamabad / Rawalpindi', phrase: 'DHA Islamabad', re: /\bdha\s+(?:islamabad|rawalpindi|isb|pindi)\b/i },
  { id: 'dha-lhr', label: 'DHA Lahore', phrase: 'DHA Lahore', re: /\bdha\s+(?:lahore|lhr)\b/i },
  { id: 'dha-khi', label: 'DHA Karachi', phrase: 'DHA Karachi', re: /\bdha\s+(?:karachi|khi)\b/i },
  { id: 'dha-pew', label: 'DHA Peshawar', phrase: 'DHA Peshawar', re: /\bdha\s+(?:peshawar|pew)\b/i },
  { id: 'dha', label: 'DHA', phrase: 'DHA', re: /\bdha\b/i, hidden: true },
  { id: 'bahria-khi', label: 'Bahria Town Karachi', phrase: 'Bahria Town Karachi', re: /\bbahria(?:\s+town)?\s+karachi\b/i },
  { id: 'bahria-lhr', label: 'Bahria Town Lahore', phrase: 'Bahria Town Lahore', re: /\bbahria(?:\s+town)?\s+lahore\b/i, hidden: true },
  { id: 'bahria', label: 'Bahria Town Rawalpindi / Islamabad', phrase: 'Bahria Town Rawalpindi', re: /\bbahria(?:\s+town)?(?:\s+(?:rawalpindi|islamabad))?\b/i },
  { id: 'cda', label: 'CDA Islamabad', phrase: 'CDA Islamabad', re: /\b(?:cda(?:\s+islamabad)?|islamabad)\b/i },
  { id: 'lda', label: 'LDA Lahore', phrase: 'LDA Lahore', re: /\b(?:lda(?:\s+lahore)?|lahore)\b/i },
  { id: 'rda', label: 'RDA Rawalpindi', phrase: 'RDA Rawalpindi', re: /\b(?:rda(?:\s+rawalpindi)?|rawalpindi)\b/i },
  { id: 'kda', label: 'KDA / SBCA Karachi', phrase: 'KDA Karachi', re: /\b(?:(?:kda|sbca)(?:\s+karachi)?|karachi)\b/i },
  { id: 'pda', label: 'PDA Peshawar', phrase: 'PDA Peshawar', re: /\b(?:pda(?:\s+peshawar)?|peshawar)\b/i },
  { id: 'qda', label: 'QDA Quetta', phrase: 'QDA Quetta', re: /\b(?:qda(?:\s+quetta)?|quetta)\b/i },
];
export const CITY_OPTIONS = CITIES.filter((c) => !c.hidden);

const AREA = /\b\d+(?:\.\d+)?[\s-]*(?:marla|kanal)s?\b(?:\s+(?:house|home|plot))?/i;
const DIMS = /\b\d+(?:\.\d+)?\s*(?:ft|feet|')?\s*(?:x|×|by)\s*\d+(?:\.\d+)?(?:\s*(?:ft|feet)\b|')?/i;
const ON_PLOT = /\bhouse\s+on\s+an?\s+\d+(?:\.\d+)?\s*(?:x|×|by)\s*\d+(?:\.\d+)?\s+plot\b/i;
const WORDS: Record<string, number> = { single: 1, one: 1, double: 2, two: 2, triple: 3, three: 3, four: 4 };
const NUM = '(\\d+|single|double|triple|one|two|three|four)';

export type CountKind = 'storeys' | 'bedrooms' | 'cars';
const COUNT: Record<CountKind, { re: RegExp; say: (n: number) => string; min: number; max: number }> = {
  storeys: { re: new RegExp(`\\b${NUM}[\\s-]*(?:storeys?|story|stories|manzil|floors)\\b`, 'i'), say: (n) => `${n} storey`, min: 1, max: 3 },
  bedrooms: { re: new RegExp(`\\b${NUM}[\\s-]*bed(?:[\\s-]*rooms?|s)?\\b`, 'i'), say: (n) => `${n} bedroom${n === 1 ? '' : 's'}`, min: 1, max: 8 },
  cars: { re: new RegExp(`\\b(?:${NUM}[\\s-]*)?cars?[\\s-]*(?:porch|parking|garage)\\b|\\b${NUM}[\\s-]*cars?\\b`, 'i'), say: (n) => `${n}-car porch`, min: 1, max: 4 },
};
/** "1 ground bedroom, 2 first floor bedrooms": the person set beds floor by floor, so one total must not overwrite it. */
const BEDS_BY_FLOOR = /\b\d+\s+(?:ground|first|second|upper|lower)(?:[\s-]*floor)?\s+bed/i;

export function tidy(text: string): string {
  return text
    .replace(/\(\s*\)/g, '')
    .replace(/\s+/g, ' ')
    .replace(/\s+,/g, ',')
    .replace(/,(?:\s*,)+/g, ',')
    .replace(/,(?=\S)/g, ', ')
    .replace(/^[\s,]+|[\s,]+$/g, '');
}

const add = (text: string, phrase: string) => tidy(text.trim() ? `${tidy(text)}, ${phrase}` : phrase);
const swap = (text: string, re: RegExp, phrase: string) => (re.test(text) ? tidy(text.replace(re, () => phrase)) : add(text, phrase));

export function getPlot(text: string): PlotChoice | null {
  const d = text.match(/\b(\d+(?:\.\d+)?)\s*(?:ft|feet|')?\s*(?:x|×|by)\s*(\d+(?:\.\d+)?)/i);
  if (d) {
    const w = Number(d[1]), l = Number(d[2]);
    return PLOTS.find((p) => p.w === w && p.l === l) || { id: 'custom', label: `${w} x ${l} ft`, w, l };
  }
  const a = text.match(/\b(\d+(?:\.\d+)?)[\s-]*(marla|kanal)/i);
  if (!a) return null;
  return PLOTS.find((p) => p.label.toLowerCase() === `${Number(a[1])} ${a[2].toLowerCase()}`) || null;
}

export function setPlot(text: string, p: { label?: string; w: number; l: number }): string {
  const known = PLOTS.find((q) => q.w === p.w && q.l === p.l);
  const phrase = known ? `${known.label.toLowerCase()} house ${p.w}x${p.l}` : `house on a ${p.w}x${p.l} plot`;
  // "house on a 40x68 plot" is one thing to replace, not only its numbers
  let t = text.replace(ON_PLOT, (m) => m.match(DIMS)?.[0] ?? m);
  if (AREA.test(t)) t = t.replace(AREA, '\u0001');
  else if (DIMS.test(t)) t = t.replace(DIMS, '\u0001');
  else t = t.trim() ? `\u0001, ${t}` : '\u0001';
  t = t.replace(DIMS, '').replace('\u0001', phrase).replace(/\bhouse on a house\b/i, 'house');
  return tidy(t);
}

export function getCount(text: string, kind: CountKind): number | null {
  const m = text.match(COUNT[kind].re);
  if (!m) return null;
  const raw = (m[1] || m[2] || '').toLowerCase();
  if (!raw) return 1; // "car porch" without a number
  return WORDS[raw] ?? Number(raw);
}
export const countLimits = (kind: CountKind) => ({ min: COUNT[kind].min, max: COUNT[kind].max });
export const bedsByFloor = (text: string) => BEDS_BY_FLOOR.test(text);
export function setCount(text: string, kind: CountKind, n: number): string {
  const { re, say, min, max } = COUNT[kind];
  return swap(text, re, say(Math.max(min, Math.min(max, n))));
}

/** A change the engine tried on this brief (server: architect_interview.check_fit). */
export interface TriedChange {
  label: string;
  storeys?: number;
  bedrooms?: number;
  cars?: number;
  drawing?: boolean;
  /** it relaxes the person's own setbacks, house size or position */
  site?: boolean;
  without?: string[];
}
const EXTRA_WORDS: Record<string, RegExp> = {
  study: /\b(?:study(?:\s+room)?|home\s+office|library)\b/gi,
  gym: /\bgym\b/gi,
  prayer: /\bprayer(?:\s+(?:room|area))?\b/gi,
  laundry: /\blaundry(?:\s+room)?\b/gi,
  servant: /\bservant(?:'?s)?(?:\s+(?:quarters?|room))?\b/gi,
  powder: /\b(?:powder(?:\s+room)?|guest\s+(?:toilet|bath(?:room)?|washroom))\b/gi,
};

/** Writes a tested change into the brief, touching only what the change is about. */
export function applyChange(text: string, c: TriedChange): string {
  let t = text;
  if (c.site) t = t.split(',').filter((x) => !/setback|build only|in the cent(?:re|er)|marla house on it/i.test(x)).join(',');
  if (c.storeys && c.storeys !== getCount(t, 'storeys')) t = setCount(t, 'storeys', c.storeys);
  if (c.bedrooms && (c.bedrooms !== getCount(t, 'bedrooms') || /distribute/i.test(c.label))) {
    if (BEDS_BY_FLOOR.test(t)) {
      t = t.replace(/\b\d+\s+(?:ground|first|second|upper|lower)(?:[\s-]*floor)?\s+bed(?:\s*room)?s?\b/gi, '');
    }
    t = setCount(t, 'bedrooms', c.bedrooms);
  }
  if (c.cars === 0) t = add(t.replace(new RegExp(COUNT.cars.re.source, 'gi'), ''), 'no car porch');
  else if (c.cars && getCount(t, 'cars') !== null && c.cars !== getCount(t, 'cars')) t = setCount(t, 'cars', c.cars);
  if (c.drawing === false && hasRoom(t, 'drawing') && !/no separate drawing/i.test(t)) t = add(toggleRoom(t, 'drawing'), 'no separate drawing room');
  for (const k of c.without || []) if (EXTRA_WORDS[k]) t = t.replace(EXTRA_WORDS[k], '');
  return tidy(t);
}

export const hasRoom = (text: string, id: string) => !!ROOMS.find((r) => r.id === id)?.re.test(text);
export function toggleRoom(text: string, id: string): string {
  const r = ROOMS.find((q) => q.id === id);
  if (!r) return text;
  if (!r.re.test(text)) return add(text, r.phrase);
  return tidy(text.replace(new RegExp(r.re.source, 'gi'), ''));
}

/** "wood" in a cladding request or "classic band plan" is not the style; only what the style list knows counts. */
export const getStyle = (text: string) => STYLES.find((s) => s.re.test(text)) || null;
export function setStyle(text: string, id: string): string {
  const s = STYLES.find((q) => q.id === id);
  if (!s) return text;
  const now = getStyle(text);
  return now ? tidy(text.replace(now.re, () => s.phrase)) : add(text, s.phrase);
}

export const getCity = (text: string) => CITIES.find((c) => c.re.test(text)) || null;
export function setCity(text: string, id: string): string {
  const now = getCity(text);
  const c = CITIES.find((q) => q.id === id);
  if (!c) return now ? tidy(text.replace(now.re, '')) : text;
  return now ? tidy(text.replace(now.re, () => c.phrase)) : add(text, c.phrase);
}
