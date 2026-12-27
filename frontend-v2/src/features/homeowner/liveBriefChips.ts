import type { BriefReading } from './BriefReviewGate';
import { getStyle } from './briefText';
import { formatDimensionsFtIn } from '../../domain/units';

export interface BriefChipItem {
  id: string;
  label: string;
  value?: string;
  status: 'found' | 'missing' | 'conflict';
  reason?: string;
  placeholder: string;
  prefix?: string;
}

const KNOWN_AUTHORITIES: Array<{ re: RegExp; label: string }> = [
  { re: /\bcda\b/i, label: 'CDA Islamabad' },
  { re: /\blda\b/i, label: 'LDA Lahore' },
  { re: /\bdha\s+peshawar\b/i, label: 'DHA Peshawar' },
  { re: /\bdha\s+karachi\b/i, label: 'DHA Karachi' },
  { re: /\bdha\s+multan\b/i, label: 'DHA Multan' },
  { re: /\bdha\s+gujranwala\b/i, label: 'DHA Gujranwala' },
  { re: /\bdha\s+quetta\b/i, label: 'DHA Quetta' },
  { re: /\bdha\b/i, label: 'DHA' },
  { re: /\bbahria\b/i, label: 'Bahria Town' },
  { re: /\brda\b/i, label: 'RDA Rawalpindi' },
  { re: /\b(?:kda|sbca)\b/i, label: 'KDA / SBCA Karachi' },
  { re: /\b(?:fda|faisalabad)\b/i, label: 'FDA Faisalabad' },
  { re: /\bpda\b/i, label: 'PDA Peshawar' },
  { re: /\b(?:qda|quetta)\b/i, label: 'QDA Quetta' },
  { re: /\bpeshawar\b/i, label: 'Peshawar' },
  { re: /\bislamabad\b/i, label: 'Islamabad' },
  { re: /\blahore\b/i, label: 'Lahore' },
  { re: /\bkarachi\b/i, label: 'Karachi' },
  { re: /\brawalpindi\b/i, label: 'Rawalpindi' },
];

/** Commercial buildings the engine designs (generation/commercial.py): same patterns as the server. */
const COMMERCIAL: { re: RegExp; label: string }[] = [
  { re: /\b(school|academy|montessori|madrasa|madrassa|college|tuition cent(?:er|re))\b/i, label: 'School' },
  { re: /\b(restaurant|cafe|caf\u00e9|dhaba|eatery|food court|diner|bakery|coffee shop|bbq)\b/i, label: 'Restaurant' },
  { re: /\b(plaza|shopping (?:centre|center|mall)|mall|commercial (?:building|plaza|block)|shops? and offices|office (?:building|block|plaza)|corporate office|offices|shops)\b/i, label: 'Shops + offices plaza' },
];
const HOUSE_WORDS = /\b(house|home|ghar|bed ?rooms?|villa|bungalow|residence)\b/i;

export function commercialType(prompt: string): string | null {
  for (const c of COMMERCIAL) {
    if (c.re.test(prompt)) {
      if (HOUSE_WORDS.test(prompt) && !/\b(plaza|mall)\b/i.test(prompt)) return null;
      return c.label;
    }
  }
  return null;
}

export function extractAuthorityLabel(prompt: string, reading: BriefReading | null): string | null {
  const src = `${reading?.setbacks?.front_source || ''} ${reading?.understood_as || ''} ${prompt}`;
  for (const item of KNOWN_AUTHORITIES) {
    if (item.re.test(src)) return item.label;
  }
  return null;
}

function matchCount(text: string, re: RegExp): string | null {
  const m = text.match(re);
  return m ? m[1] : null;
}

export function buildLiveBriefChips(
  prompt: string,
  reading: BriefReading | null
): { chips: BriefChipItem[]; authority: string | null } {
  const checklist = (reading?.checklist || []).join(' · ');
  const combined = `${prompt} ${checklist} ${reading?.understood_as || ''}`;
  const conflicts = reading?.conflicts || [];

  const findConflict = (kw: RegExp): string | null => {
    for (const c of conflicts) {
      const msg = typeof c === 'string' ? c : c?.reason || c?.message || JSON.stringify(c);
      if (kw.test(msg)) return msg;
    }
    return null;
  };

  // 1. Plot
  const plotConflict = findConflict(/plot|size|area|marla|kanal|dimension|setback/i);
  const promptPlotMatch =
    prompt.match(/\b(\d+(?:\.\d+)?)\s*(marla|kanal)\b/i) ||
    prompt.match(/\b(\d+)\s*[x×]\s*(\d+)\b/i);
  const plotLabel =
    reading?.plot?.width_ft && reading?.plot?.length_ft
      ? `${formatDimensionsFtIn(reading.plot.width_ft, reading.plot.length_ft)}${
          reading.plot.label ? ` (${reading.plot.label})` : ''
        }`
      : promptPlotMatch
      ? promptPlotMatch[0]
      : null;

  // 2. City / Authority
  const authority = extractAuthorityLabel(prompt, reading);

  // 3. Facing
  const facingMatch = combined.match(/\b(north|south|east|west)(?:[\s-]*(?:east|west))?\s*(?:facing|face|front)\b/i)
    || combined.match(/\bfacing\s*(north|south|east|west)\b/i);
  const facingDir = facingMatch ? `${facingMatch[1][0].toUpperCase()}${facingMatch[1].slice(1).toLowerCase()} facing` : null;
  // a corner plot is a site fact on its own: the design puts the open strip on the link-road side, so facing is
  // optional then (it only turns the north arrow)
  const corner = /\bcorner\b/i.test(combined);
  const facing = facingDir && corner ? `${facingDir}, corner plot` : facingDir || (corner ? 'Corner plot' : null);

  // 4. Storeys
  const storeysConflict = findConflict(/storey|floor|manzil|height/i);
  const promptStoreys = matchCount(combined, /\b(\d+)\s*(?:storey|storeys|story|stories|manzil|floors?)\b/i);
  const storeysVal = reading?.storeys
    ? `${reading.storeys} storey`
    : promptStoreys
    ? `${promptStoreys} storey`
    : null;

  // 5. Bedrooms
  const bedConflict = findConflict(/bed|kamr/i);
  const beds = matchCount(combined, /(\d+)\s*(?:bed(?:room)?s?|kamr(?:ay|e|a))/i);

  // 6. Baths: only what the person wrote. The server's reading always lists a bath, and showing "1 baths" as
  // understood on a 4-bedroom brief was wrong.
  const baths = matchCount(prompt, /(\d+)\s*(?:bath(?:room)?s?|washroom)/i)
    || (/attached bath/i.test(prompt) && beds ? `${beds} attached` : null);

  // 7. Cars
  const cars = matchCount(combined, /(\d+)[\s-]*(?:car\s*porch|cars?|garage)/i)
    || (/\bcar\s*porch\b|\bgarage\b/i.test(combined) ? '1 car porch' : null);

  // 8. Rooms
  const roomKeywords = [
    ['drawing', 'Drawing'],
    ['dining', 'Dining'],
    ['lounge', 'Lounge'],
    ['kitchen', 'Kitchen'],
    ['servant', 'Servant'],
    ['prayer', 'Prayer'],
    ['study', 'Study'],
    ['gym', 'Gym'],
    ['store\\b', 'Store'],
    ['mumty', 'Mumty'],
    ['lawn', 'Lawn'],
  ] as const;
  const foundRooms = roomKeywords
    .filter(([kw]) => new RegExp(`\\b${kw}`, 'i').test(combined))
    .map(([, label]) => label);

  // 9. Style
  const promptStyleMatch = combined.match(/\b(modern|contemporary|spanish|classical|traditional|minimalist|mediterranean|victorian|colonial)\b/i);
  const picked = getStyle(prompt);
  const styleVal = picked && picked.id !== 'boxframe'
    ? picked.label
    : reading?.style && reading.style !== 'auto'
      ? reading.style
      : promptStyleMatch
      ? `${promptStyleMatch[1][0].toUpperCase()}${promptStyleMatch[1].slice(1).toLowerCase()}`
      : null;

  const chips: BriefChipItem[] = [
    {
      id: 'plot',
      label: 'Plot',
      value: plotLabel || undefined,
      status: plotConflict ? 'conflict' : plotLabel ? 'found' : 'missing',
      reason: plotConflict || undefined,
      placeholder: 'e.g. 10 marla 35x65',
    },
    {
      id: 'authority',
      label: 'City / Authority',
      value: authority || undefined,
      status: authority ? 'found' : 'missing',
      placeholder: 'e.g. CDA Islamabad',
    },
    {
      id: 'facing',
      label: corner ? 'Facing / corner' : 'Facing',
      value: facing || undefined,
      status: facing ? 'found' : 'missing',
      placeholder: 'e.g. North facing',
    },
    {
      id: 'storeys',
      label: 'Storeys',
      value: storeysVal || undefined,
      status: storeysConflict ? 'conflict' : storeysVal ? 'found' : 'missing',
      reason: storeysConflict || undefined,
      placeholder: 'e.g. 2 storey',
    },
    {
      id: 'bedrooms',
      label: 'Bedrooms',
      value: beds ? `${beds} ${beds === '1' ? 'bedroom' : 'bedrooms'}` : undefined,
      status: bedConflict ? 'conflict' : beds ? 'found' : 'missing',
      reason: bedConflict || undefined,
      placeholder: 'e.g. 4 bedrooms',
    },
    {
      id: 'baths',
      label: 'Baths',
      value: baths ? `${baths} ${baths === '1' ? 'bath' : 'baths'}` : undefined,
      status: baths ? 'found' : 'missing',
      placeholder: 'e.g. 4 baths',
    },
    {
      id: 'cars',
      label: 'Cars',
      value: cars ? `${cars}` : undefined,
      status: cars ? 'found' : 'missing',
      placeholder: 'e.g. 2-car porch',
    },
    {
      id: 'rooms',
      label: 'Rooms',
      value: foundRooms.length ? foundRooms.join(', ') : undefined,
      status: foundRooms.length ? 'found' : 'missing',
      placeholder: 'e.g. drawing, dining, kitchen, TV lounge',
    },
    {
      id: 'style',
      label: 'Style',
      value: styleVal || undefined,
      status: styleVal ? 'found' : 'missing',
      placeholder: 'e.g. Modern architectural',
    },
  ];

  const building = commercialType(prompt || '');
  if (building) {
    // a plaza / school / restaurant: no bedrooms, baths or car porch to ask about
    const keep = chips.filter((c) => !['bedrooms', 'baths', 'cars', 'rooms', 'facing'].includes(c.id));
    keep.splice(1, 0, { id: 'building', label: 'Building type', value: building, status: 'found', placeholder: '' });
    return { chips: keep, authority };
  }
  return { chips, authority };
}
