/**
 * Real numbers shown on the public site. Every value here is copied from a file in the repo; the source is
 * written next to it. Do not add a number without a source (CLAUDE.md: never invent regulation values or prices).
 */

import facts from '../../seo/facts.json';
import { HOUSES } from '../../seo/pages';

/** The house in the hero, the scroll story and the cost card: gallery 10 Marla (public/gallery/manifest.json). */
export const HERO_HOUSE = {
  designId: 'archi_35x65_modern_con_184dcc',
  plot: '10 Marla',
  sizeFt: "35' × 65'",
  place: 'DHA Islamabad',
  storeys: 2,
  bedrooms: 4,
  style: 'Modern box-frame',
  scene: '/hero/scene3d_10m.json', // copy of output/web_generated/<designId>/<designId>_scene3d.json
  poster: '/gallery/10m/3d_front_right.webp',
  plan: '/gallery/10m/plan.webp',
  planFirst: '/gallery/10m/plan_first.webp',
  elevation: '/gallery/10m/elevation.webp',
  view3d: '/gallery/10m/3d_front_left.webp',
} as const;

const hero = HOUSES.find((h) => h.key === '10m')!;

/** src/seo/facts.json (scripts/build_search_pages.py): the same plan as the pictures, at standard finish. Concept estimate, PKR. */
export const HERO_COST = {
  grandTotal: hero.cost.total,
  groups: [
    { label: 'Grey structure materials', pkr: hero.cost.grey },
    { label: 'Finishing', pkr: hero.cost.finishing },
    { label: 'Labour', pkr: hero.cost.labour },
  ],
  generated: new Date(`${facts.made}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }),
};

/** Estimate per gallery house, from the same file. */
export const GALLERY_COST: Record<string, number | undefined> = Object.fromEntries(HOUSES.map((h) => [h.id, h.cost.total]));

/** output/web_generated/archi_35x65_modern_con_184dcc/layout_ai.json "brief" (the real brief of the hero house). */
export const HERO_BRIEF = {
  text: '10 marla house 35x65 in DHA Islamabad, double storey, 4 bedrooms with attached baths, drawing room, dining, kitchen, lounge, servant room, car porch for 2 cars',
  fields: [
    { label: 'Authority', value: 'DHA Islamabad' },
    { label: 'Plot', value: "10 Marla (35' × 65')" },
    { label: 'Floors', value: '2' },
    { label: 'Bedrooms', value: '4' },
  ],
} as const;

/** Same clause as HERO_RULES, verbatim page text (rules_table quote, quote_check verbatim_in_page_text). */
export const HERO_RULES_QUOTE = '250 to 399 70% (including car porch) 10 3 3 3';

/** data/rules/rules_table.csv rows R0184-R0187: DHA Islamabad & Rawalpindi, 250 to 399 sq yd (the hero plot is 252.8 sq yd). */
export const HERO_RULES = {
  authority: 'DHA Islamabad & Rawalpindi',
  document: 'Revised Byelaws & Regulations 2022 (updated 2023)',
  clause: '8.54',
  page: 46,
  band: '250 to 399 sq yd',
  rows: [
    { id: 'R0184', label: 'Front setback', value: '10 ft' },
    { id: 'R0185', label: 'Rear setback', value: '3 ft' },
    { id: 'R0186', label: 'Side setback', value: '3 ft' },
    { id: 'R0187', label: 'Second side', value: '3 ft' },
  ],
} as const;

/** data/rules/rules_table.csv rows R0007-R0009 (status verified_quote, quote matched in the PDF page text). */
export const LDA_RULE = {
  authority: 'LDA',
  document: 'LDA Building and Zoning Regulations 2019',
  clause: '2.2.1',
  page: 12,
  band: '10 to 30 Marla',
  rows: [
    { id: 'R0007', label: 'Front', value: '10 ft' },
    { id: 'R0008', label: 'Rear', value: '7 ft' },
    { id: 'R0009', label: 'Side (one side)', value: '5 ft' },
  ],
  quote: '10 Marlas to 30 Marlas 10 ft (3.05 m) 7-ft (2.13 m) 5 ft (1.52 m)',
} as const;

/** data/d11_evaluation/eval_prompts.jsonl, eval_id ev_13: the brief and the fields it must produce. */
export const ROMAN_URDU_BRIEF = {
  text: 'Mujhe 5 marla ka ghar chahiye DHA Lahore mein, 3 kamray, 2 manzil, gari ki jagah.',
  fields: [
    { label: 'Authority', value: 'DHA Lahore' },
    { label: 'Plot', value: '5 Marla' },
    { label: 'Floors', value: '2' },
    { label: 'Bedrooms', value: '3' },
  ],
  source: 'Evaluation brief ev_13',
} as const;

/** Counts from data/rules/rules_table.csv (1031 rows, 27 Dec 2026). */
export const RULES_COVERAGE = {
  rows: 1031,
  verbatimRows: 401, // quote_check = verbatim_in_page_text
  authorities: ['CDA', 'LDA', 'RDA', 'DHA Lahore', 'DHA Islamabad & Rawalpindi', 'Bahria Town (Rwp/Isb)', 'SBCA Karachi', 'DHA Karachi', 'FDA Faisalabad', 'DHA Multan', 'DHA Gujranwala', 'PDA Peshawar', 'DHA Peshawar', 'Quetta (Balochistan Rules)', 'DHA Quetta'],
} as const;

export function formatPkr(n: number): string {
  return `Rs ${n.toLocaleString('en-US')}`;
}

export function formatCrore(n: number): string {
  return `Rs ${(n / 10_000_000).toFixed(2)} crore`;
}
