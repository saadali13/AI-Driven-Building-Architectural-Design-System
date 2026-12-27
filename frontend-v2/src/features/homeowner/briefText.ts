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
  { id: 'kitchen', label: 'Kitchen', phrase: 'kitchen', re: /\b(?:double\s+|open\s+|closed\s+)?kitchen\b/i },
  { id: 'dirty', label: 'Dirty kitchen', phrase: 'dirty kitchen', re: /\bdirty\s+kitchen\b/i },
  { id: 'attached', label: 'Attached baths', phrase: 'attached baths', re: /\b(?:with\s+)?attached\s+(?:bath(?:room)?s?|washrooms?)\b/i },
  { id: 'lawn', label: 'Front lawn', phrase: 'front lawn', re: /\b(?:front\s+)?lawn\b/i },
  { id: 'servant', label: 'Servant quarter', phrase: 'servant quarter', re: /\bservant(?:'?s)?(?:\s+(?:quarters?|room))?\b/i },
  { id: 'study', label: 'Study', phrase: 'study room', re: /\b(?:study(?:\s+room)?|home\s+office)\b/i },
  { id: 'prayer', label: 'Prayer room', phrase: 'prayer room', re: /\bprayer(?:\s+(?:room|area))?\b/i },
  { id: 'store', label: 'Store', phrase: 'store room', re: /\bstore(?:\s*room)?\b/i },
  { id: 'laundry', label: 'Laundry', phrase: 'laundry', re: /\blaundry(?:\s+room)?\b/i },
  { id: 'powder', label: 'Guest toilet', phrase: 'guest toilet', re: /\b(?:powder(?:\s+room)?|guest\s+(?:toilet|bath(?:room)?|washroom))\b/i },
  { id: 'gym', label: 'Gym', phrase: 'gym', re: /\bgym\b/i },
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
  { id: 'dha-mul', label: 'DHA Multan', phrase: 'DHA Multan', re: /\bdha\s+multan\b/i },
  { id: 'dha-guj', label: 'DHA Gujranwala', phrase: 'DHA Gujranwala', re: /\bdha\s+gujranwala\b/i },
  { id: 'dha-qta', label: 'DHA Quetta', phrase: 'DHA Quetta', re: /\bdha\s+quetta\b/i },
  { id: 'dha', label: 'DHA', phrase: 'DHA', re: /\bdha\b/i, hidden: true },
  { id: 'bahria-khi', label: 'Bahria Town Karachi', phrase: 'Bahria Town Karachi', re: /\bbahria(?:\s+town)?\s+karachi\b/i },
  { id: 'bahria-lhr', label: 'Bahria Town Lahore', phrase: 'Bahria Town Lahore', re: /\bbahria(?:\s+town)?\s+lahore\b/i, hidden: true },
  { id: 'bahria', label: 'Bahria Town Rawalpindi / Islamabad', phrase: 'Bahria Town Rawalpindi', re: /\bbahria(?:\s+town)?(?:\s+(?:rawalpindi|islamabad))?\b/i },
  { id: 'cda', label: 'CDA Islamabad', phrase: 'CDA Islamabad', re: /\b(?:cda(?:\s+islamabad)?|islamabad)\b/i },
  { id: 'lda', label: 'LDA Lahore', phrase: 'LDA Lahore', re: /\b(?:lda(?:\s+lahore)?|lahore)\b/i },
  { id: 'rda', label: 'RDA Rawalpindi', phrase: 'RDA Rawalpindi', re: /\b(?:rda(?:\s+rawalpindi)?|rawalpindi)\b/i },
  { id: 'kda', label: 'KDA / SBCA Karachi', phrase: 'KDA Karachi', re: /\b(?:(?:kda|sbca)(?:\s+karachi)?|karachi)\b/i },
  { id: 'fda', label: 'FDA Faisalabad', phrase: 'FDA Faisalabad', re: /\b(?:fda(?:\s+faisalabad)?|faisalabad)\b/i },
  { id: 'pda', label: 'PDA Peshawar', phrase: 'PDA Peshawar', re: /\b(?:pda(?:\s+peshawar)?|peshawar)\b/i },
  { id: 'qda', label: 'QDA Quetta', phrase: 'QDA Quetta', re: /\b(?:qda(?:\s+quetta)?|quetta)\b/i },
];

/** The same authorities under their city, for the lists. */
export const CITY_GROUPS: { area: string; items: CityChoice[] }[] = [
  ['Islamabad and Rawalpindi', ['cda', 'rda', 'dha-isb', 'bahria']],
  ['Lahore', ['lda', 'dha-lhr']],
  ['Karachi', ['kda', 'dha-khi', 'bahria-khi']],
  ['Faisalabad, Multan, Gujranwala', ['fda', 'dha-mul', 'dha-guj']],
  ['Peshawar', ['pda', 'dha-pew']],
  ['Quetta', ['qda', 'dha-qta']],
].map(([area, ids]) => ({ area: area as string, items: (ids as string[]).map((id) => CITIES.find((c) => c.id === id)!) }));
export const CITY_OPTIONS = CITY_GROUPS.flatMap((g) => g.items);

const AREA = /\b\d+(?:\.\d+)?[\s-]*(?:marla|kanal)s?\b(?:\s+(?:house|home|plot))?/i;
const DIMS = /\b\d+(?:\.\d+)?\s*(?:ft|feet|')?\s*(?:x|×|by)\s*\d+(?:\.\d+)?(?:\s*(?:ft|feet)\b|')?/i;
const ON_PLOT = /\bhouse\s+on\s+an?\s+\d+(?:\.\d+)?\s*(?:x|×|by)\s*\d+(?:\.\d+)?\s+plot\b/i;
const WORDS: Record<string, number> = { single: 1, one: 1, double: 2, two: 2, triple: 3, three: 3, four: 4 };
const NUM = '(\\d+|single|double|triple|one|two|three|four)';

export type CountKind = 'storeys' | 'bedrooms' | 'cars';
const COUNT: Record<CountKind, { re: RegExp; say: (n: number) => string; min: number; max: number }> = {
  storeys: { re: new RegExp(`\\b${NUM}[\\s-]*(?:storeys?|story|stories|manzil|floors)\\b`, 'i'), say: (n) => `${n} storey`, min: 1, max: 3 },
  bedrooms: { re: new RegExp(`\\b${NUM}[\\s-]*bed(?:[\\s-]*rooms?|s)?\\b`, 'i'), say: (n) => `${n} bedroom${n === 1 ? '' : 's'}`, min: 1, max: 8 },
  cars: { re: new RegExp(`\\b(?:no\\s+|${NUM}[\\s-]*)?cars?[\\s-]*(?:porch|parking|garage)\\b|\\b${NUM}[\\s-]*cars?\\b`, 'i'), say: (n) => (n ? `${n}-car porch` : 'no car porch'), min: 0, max: 4 },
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
  if (/^no\b/i.test(m[0])) return 0;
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

const NO_DRAWING = /\bno\s+(?:separate\s+)?drawing(?:\s+room)?\b/gi;
/** "dirty kitchen" is a second room: it must not count as the kitchen, nor go when the kitchen goes. */
const DIRTY = /\bdirty\s+kitchen\b/gi;
const masked = (text: string, id: string) => (id === 'kitchen' ? text.replace(DIRTY, '\u0002') : id === 'drawing' ? text.replace(NO_DRAWING, '') : text);

export const hasRoom = (text: string, id: string) => !!ROOMS.find((r) => r.id === id)?.re.test(masked(text, id));
export function toggleRoom(text: string, id: string): string {
  const r = ROOMS.find((q) => q.id === id);
  if (!r) return text;
  if (!hasRoom(text, id)) return add(id === 'drawing' ? tidy(masked(text, id)) : text, r.phrase);
  return tidy(masked(text, id).replace(new RegExp(r.re.source, 'gi'), '').replace(/\u0002/g, 'dirty kitchen'));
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

const FACING = /\b(north|south|east|west)[\s-]*(?:facing|face)\b/i;
export function getFacing(text: string): string {
  const m = text.match(FACING);
  return m ? m[1][0].toUpperCase() + m[1].slice(1).toLowerCase() : '';
}
export function setFacing(text: string, dir: string): string {
  if (!dir) return tidy(text.replace(FACING, ''));
  return swap(text, FACING, `${dir} facing`);
}

const CORNER = /\bcorner(?:\s+(?:plot|house))?\b/i;
export const isCorner = (text: string) => CORNER.test(text);
export const setCorner = (text: string, on: boolean): string =>
  on ? (isCorner(text) ? text : add(text, 'corner plot')) : tidy(text.replace(CORNER, ''));

export type SetbackSide = 'front' | 'rear' | 'left' | 'right';
export type Setbacks = Record<SetbackSide, string>;
export const SETBACK_SIDES: SetbackSide[] = ['front', 'rear', 'left', 'right'];
const SETBACK_ITEM = '\\d+(?:\\.\\d+)?\\s*(?:ft|feet)\\s*(?:front|rear|left|right)';
const SETBACKS = new RegExp(`\\bsetbacks?\\s*:?\\s*${SETBACK_ITEM}(?:\\s*,\\s*${SETBACK_ITEM})*`, 'i');
/** The person's own setbacks, as the page writes them: "setbacks: 8 ft front, 5 ft rear". */
export function getSetbacks(text: string): Setbacks {
  const out: Setbacks = { front: '', rear: '', left: '', right: '' };
  for (const m of (text.match(SETBACKS)?.[0] || '').matchAll(/(\d+(?:\.\d+)?)\s*(?:ft|feet)\s*(front|rear|left|right)/gi)) {
    out[m[2].toLowerCase() as SetbackSide] = m[1];
  }
  return out;
}
export const setbackPhrase = (v: Setbacks): string => {
  const said = SETBACK_SIDES.filter((k) => /^\d+(\.\d+)?$/.test(v[k].trim())).map((k) => `${Number(v[k])} ft ${k}`);
  return said.length ? `setbacks: ${said.join(', ')}` : '';
};
export function setSetbacks(text: string, v: Setbacks): string {
  const phrase = setbackPhrase(v);
  if (!phrase) return tidy(text.replace(SETBACKS, ''));
  return swap(text, SETBACKS, phrase);
}

/** What a house of this size usually has, so nobody starts from a plan that cannot fit. */
export function usualHouse(sqft: number): { storeys: number; bedrooms: number; cars: number; rooms: string[] } {
  const base = ['lounge', 'kitchen', 'attached'];
  if (sqft < 1000) return { storeys: 2, bedrooms: 2, cars: 0, rooms: base };
  if (sqft < 1300) return { storeys: 2, bedrooms: 3, cars: 1, rooms: base };
  if (sqft < 2000) return { storeys: 2, bedrooms: 3, cars: 1, rooms: ['drawing', ...base] };
  if (sqft < 3500) return { storeys: 2, bedrooms: 4, cars: 1, rooms: ['drawing', 'dining', ...base] };
  return { storeys: 2, bedrooms: 5, cars: 2, rooms: ['drawing', 'dining', ...base, 'powder', 'lawn'] };
}

/** The next thing the brief does not say yet, most important first, with answers that write themselves into it. */
export interface NextStep {
  id: string;
  ask: string;
  picks: { label: string; apply: (text: string) => string }[];
}
export const KEY_DETAILS = ['plot', 'city', 'storeys', 'bedrooms', 'cars', 'rooms', 'style'] as const;
export function knownDetails(text: string): Record<(typeof KEY_DETAILS)[number], boolean> {
  const c = getCity(text);
  return {
    plot: !!getPlot(text),
    city: !!c && c.id !== 'dha',
    storeys: getCount(text, 'storeys') != null,
    bedrooms: getCount(text, 'bedrooms') != null || bedsByFloor(text),
    cars: getCount(text, 'cars') != null,
    rooms: hasRoom(text, 'lounge') || hasRoom(text, 'drawing') || hasRoom(text, 'dining'),
    style: !!getStyle(text),
  };
}
export function nextStep(text: string): NextStep | null {
  const known = knownDetails(text);
  const plot = getPlot(text);
  const usual = usualHouse(plot ? plot.w * plot.l : 1125);
  const count = (kind: CountKind, ns: number[], say: (n: number) => string) =>
    ns.map((n) => ({ label: say(n), apply: (t: string) => setCount(t, kind, n) }));
  if (!known.plot) {
    return { id: 'plot', ask: 'How big is the plot?', picks: PLOTS.filter((p) => ['3_marla', '5_marla', '7_marla', '10_marla', '1_kanal'].includes(p.id)).map((p) => ({ label: p.label, apply: (t) => setPlot(t, p) })) };
  }
  if (!known.city) {
    const dha = getCity(text)?.id === 'dha';
    const ids = dha ? ['dha-lhr', 'dha-isb', 'dha-khi', 'dha-pew', 'dha-mul', 'dha-guj', 'dha-qta'] : ['cda', 'lda', 'kda', 'dha-lhr', 'bahria', 'pda', 'fda', 'qda'];
    return { id: 'city', ask: dha ? 'Which DHA is it? Each one has its own rules.' : 'Which city or society? It sets the building rules.', picks: ids.map((id) => CITIES.find((c) => c.id === id)!).map((c) => ({ label: c.label, apply: (t) => setCity(t, c.id) })) };
  }
  if (!known.storeys) return { id: 'storeys', ask: 'How many storeys?', picks: count('storeys', [1, 2, 3], (n) => ['Single storey', '2 storeys', '3 storeys'][n - 1]) };
  if (!known.bedrooms) return { id: 'bedrooms', ask: 'How many bedrooms in all?', picks: count('bedrooms', [usual.bedrooms - 1, usual.bedrooms, usual.bedrooms + 1, usual.bedrooms + 2], (n) => `${n} bedroom${n === 1 ? '' : 's'}`) };
  if (!known.cars) return { id: 'cars', ask: 'Cars under the porch?', picks: count('cars', [0, 1, 2], (n) => (n ? `${n} car${n === 1 ? '' : 's'}` : 'No car')) };
  if (!known.rooms) {
    const put = (ids: string[]) => (t: string) => ids.reduce((x, id) => (hasRoom(x, id) ? x : toggleRoom(x, id)), t);
    return { id: 'rooms', ask: 'Which living rooms?', picks: [
      { label: 'Usual rooms for this plot', apply: put(usual.rooms) },
      { label: 'TV lounge and kitchen only', apply: put(['lounge', 'kitchen']) },
      { label: 'Add drawing and dining', apply: put(['drawing', 'dining', 'lounge', 'kitchen']) },
    ] };
  }
  if (!known.style) return { id: 'style', ask: 'Which look?', picks: ['boxframe', 'minimal', 'spanish', 'brick', 'classic'].map((id) => STYLES.find((s) => s.id === id)!).map((s) => ({ label: s.label, apply: (t) => setStyle(t, s.id) })) };
  return null;
}
