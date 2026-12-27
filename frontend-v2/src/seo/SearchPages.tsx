/**
 * Public pages for people who arrive from a search: house sizes, elevations, cost, setback rules.
 * Every number comes from facts.json (scripts/build_search_pages.py); nothing here is typed by hand.
 * These pages are also written as plain HTML at build time (prerender.tsx), so they must not use browser features.
 */
import React from 'react';
import { Link } from 'react-router-dom';
import facts from './facts.json';
import { HOUSES, SIZE_PAGES, SPECIAL, crore, type House } from './pages';

const WRAP = 'max-w-[1200px] mx-auto px-4 sm:px-6';
const PRIMARY =
  'inline-flex items-center justify-center min-h-12 px-6 rounded-[8px] bg-accent text-on-accent text-sm font-medium hover:bg-[var(--accent-hover)] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--bg)]';
const LINK = 'text-ink-900 underline decoration-[var(--muted)] underline-offset-4 hover:decoration-[var(--accent)]';
const TH = 'py-3 pr-5 text-left font-medium text-slate-500 whitespace-nowrap';
const TD = 'py-3 pr-5 align-top text-ink-900 first:min-w-32';

const pkr = (n: number) => `Rs ${n.toLocaleString('en-US')}`;
const feet = (n: number) => {
  const inches = Math.round(n * 12);
  return inches % 12 ? `${Math.floor(inches / 12)}'-${inches % 12}"` : `${inches / 12}'`;
};
const ft = (n?: number) => (n === undefined ? 'not in our table' : n === 0 ? 'none' : `${n} ft`);
const plotRange = (lo: number, hi: number) => (lo && hi ? `${lo} to ${hi} Marla` : hi ? `up to ${hi} Marla` : lo ? `${lo} Marla and above` : 'any');
const madeOn = new Date(`${facts.made}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
const pageOf = (h: House) => ({ path: SPECIAL[h.key] ?? SIZE_PAGES.find((p) => p.keys.includes(h.key))!.path });
const house = (key: string) => HOUSES.find((h) => h.key === key)!;

type Rule = {
  authority: string; band: string; document: string; sources: string[]; marla: Array<number | null>; sqyd: Array<number | null>;
  front?: number; rear?: number; side?: number; side_note?: string; coverage?: number; storeys?: number; height?: number;
  /** the band is "above lo up to hi", counted in this authority's own marla */
  upto?: boolean; marla_sqft?: number; rear_note?: string;
  /** the upper edge starts the next band */
  under?: boolean;
  /** the document on the authority's own website */
  url?: string;
};
const RULES = facts.rules as Rule[];

/** The rows that apply to a plot, joined per authority (setbacks and covered area are printed in separate tables). */
export function rulesFor(marla: number, w: number, l: number): Rule[] {
  const sqyd = Math.round((w * l) / 9);
  const names = [...new Set(RULES.map((r) => r.authority))];
  return names.flatMap((authority) => {
    const hits = RULES.filter((r) => {
      if (r.authority !== authority) return false;
      const plot = /(\d+)'x(\d+)'/.exec(r.band);
      if (plot && (Number(plot[1]) !== w || Number(plot[2]) !== l)) return false;
      if (r.sqyd[0] !== null) return (r.upto ? sqyd > r.sqyd[0]! || r.sqyd[0] === 0 : sqyd >= r.sqyd[0]!) && (r.sqyd[1] === null || (r.under ? sqyd < r.sqyd[1]! : sqyd <= r.sqyd[1]!));
      const [lo, hi] = r.marla;
      if (lo === null) return false;
      if (r.upto) {
        const m = (w * l) / (r.marla_sqft ?? 225);
        return m > lo! && (hi === null || m <= hi!);
      }
      if (lo === hi) return marla === lo;
      return marla >= lo && (hi === null || marla < hi);
    });
    if (!hits.some((r) => r.front !== undefined)) return [];
    const row = Object.assign({}, ...hits.map((r) => Object.fromEntries(Object.entries(r).filter(([, v]) => v !== undefined)))) as Rule;
    row.sources = [...new Set(hits.flatMap((r) => r.sources))];
    return [row];
  });
}

const Hero: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <header className={`${WRAP} pt-12 pb-10 lg:pt-16 space-y-5`}>
    <h1 className="font-display text-4xl sm:text-6xl text-ink-900 leading-[1.05] max-w-4xl">{title}</h1>
    <div className="text-lg text-slate-500 max-w-2xl leading-relaxed space-y-3">{children}</div>
  </header>
);

const Section: React.FC<{ title: string; intro?: React.ReactNode; children?: React.ReactNode }> = ({ title, intro, children }) => (
  <section className={`${WRAP} py-10 space-y-5`}>
    <h2 className="font-display text-3xl text-ink-900">{title}</h2>
    {intro && <p className="max-w-2xl leading-relaxed text-slate-500">{intro}</p>}
    {children}
  </section>
);

const Picture: React.FC<{ src: string; alt: string; caption: string; paper?: boolean; first?: boolean; tall?: boolean }> = ({ src, alt, caption, paper, first, tall }) => (
  <figure className="space-y-2">
    <a href={src} target="_blank" rel="noreferrer" className={`flex items-center justify-center overflow-hidden rounded-[10px] ${paper ? 'bg-white p-2' : 'bg-surface'} ${tall ? 'h-[30rem]' : 'aspect-[4/3]'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent`}>
      <img src={src} alt={alt} loading={first ? 'eager' : 'lazy'} className={paper ? 'max-h-full max-w-full object-contain' : 'h-full w-full object-cover'} />
    </a>
    <figcaption className="text-sm text-slate-500">{caption}</figcaption>
  </figure>
);

const Table: React.FC<{ label: string; head: string[]; children: React.ReactNode }> = ({ label, head, children }) => (
  <div className="overflow-x-auto" role="region" aria-label={label} tabIndex={0}>
    <table className="w-full text-sm border-t border-line">
      <thead><tr className="border-b border-line">{head.map((h) => <th key={h} scope="col" className={TH}>{h}</th>)}</tr></thead>
      <tbody className="[&>tr]:border-b [&>tr]:border-line">{children}</tbody>
    </table>
  </div>
);

const Start: React.FC<{ text: string; button?: string }> = ({ text, button = 'Start your design' }) => (
  <section className={`${WRAP} py-16 flex flex-col sm:flex-row sm:items-center justify-between gap-6`}>
    <h2 className="font-display text-3xl sm:text-4xl text-ink-900 max-w-xl">{text}</h2>
    <Link to="/signup?role=homeowner" className={PRIMARY}>{button}</Link>
  </section>
);

const OtherPages: React.FC<{ not?: string }> = ({ not }) => (
  <nav aria-label="More house designs" className={`${WRAP} pb-6 flex flex-wrap gap-x-6 gap-y-3 text-sm`}>
    {[...SIZE_PAGES.map((p) => [p.path, `${p.plot} house design`]), ['/house-map', 'House map online'], ['/3d-house-design', '3D house design'], ['/corner-house-design', 'Corner house design'], ['/single-storey-house-design', 'Single storey house'], ['/front-elevation-design', 'Front elevation design'], ['/house-construction-cost', 'House construction cost'], ['/building-bylaws', 'Setback rules'], ['/ghar-ka-naksha', 'Ghar ka naksha']]
      .filter(([path]) => path !== not)
      .map(([path, label]) => <Link key={path} to={path} className={`${LINK} inline-flex min-h-6 items-center`}>{label}</Link>)}
  </nav>
);

const Stamp: React.FC = () => (
  <p className={`${WRAP} pb-10 text-sm text-slate-500`}>These are designs to discuss. A licensed architect and a structural engineer must check and stamp the drawings before you build.</p>
);

const RoomTable: React.FC<{ house: House }> = ({ house }) => (
  <div className="grid gap-8 md:grid-cols-2">
    {house.floors.map((rooms, i) => (
      <div key={i}>
        <h3 className="pb-3 text-base font-medium text-ink-900">{i === 0 ? 'Ground floor' : 'First floor'}</h3>
        <Table label={i === 0 ? 'Ground floor rooms' : 'First floor rooms'} head={['Room', 'Size']}>
          {rooms.map((r, n) => <tr key={n}><td className={TD}>{r.name}</td><td className={`${TD} tabular-nums whitespace-nowrap`}>{feet(r.w)} x {feet(r.l)}</td></tr>)}
        </Table>
      </div>
    ))}
  </div>
);

const HouseBlock: React.FC<{ house: House; first: boolean }> = ({ house: h, first }) => {
  const g = `/gallery/${h.key}`;
  const who = `${h.plot} house, ${h.style} style`;
  return (
    <>
      <section className={`${WRAP} py-8 space-y-6`}>
        <h2 className="font-display text-3xl text-ink-900">{h.style}, {h.w} x {h.l} ft, {h.place}</h2>
        <div className="grid gap-6 md:grid-cols-2">
          <Picture src={`${g}/3d_front_right.webp`} alt={`3D view of a ${who}`} caption="3D view" first={first} />
          <Picture src={`${g}/elevation.webp`} alt={`Front elevation of a ${who}`} caption="Front elevation" paper />
          <Picture src={`${g}/plan.webp`} alt={`Ground floor plan of a ${h.w} x ${h.l} ft ${who}`} caption="Ground floor plan" paper tall />
          {h.floors.length > 1
            ? <Picture src={`${g}/plan_first.webp`} alt={`First floor plan of a ${h.w} x ${h.l} ft ${who}`} caption="First floor plan" paper tall />
            : <Picture src={`${g}/3d_front_left.webp`} alt={`The same ${who} from the other corner`} caption="From the other corner" />}
        </div>
      </section>
      <Section title="Rooms and sizes" intro={`${h.beds} bedrooms and ${h.covered_sqft.toLocaleString('en-US')} sq ft of covered area on ${h.floors.length > 1 ? 'two floors' : 'one floor'}.`}>
        <RoomTable house={h} />
      </Section>
      <Section title="What it costs to build" intro={<>About {crore(h.cost.total)}, or {pkr(h.cost.per_sqft)} per sq ft, with a standard finish. We measured this plan and used the {h.cost.city} prices in our table on {madeOn}. It is an estimate, not a quotation.</>}>
        <Table label="Cost estimate" head={['Part', 'Estimate']}>
          {[['Grey structure materials', h.cost.grey], ['Labour', h.cost.labour], ['Finishing', h.cost.finishing], ['Allowance for the unexpected (5%)', h.cost.other], ['Total', h.cost.total]].map(([a, b]) => (
            <tr key={a as string}><td className={TD}>{a}</td><td className={`${TD} tabular-nums`}>{pkr(b as number)}</td></tr>
          ))}
        </Table>
      </Section>
    </>
  );
};

const RuleTable: React.FC<{ rows: Rule[]; band?: boolean }> = ({ rows, band }) => (
  <Table label="Setback rules" head={[band ? 'Plot' : 'Authority', 'Front', 'Rear', 'Side', 'Covered area', 'Height', 'Source']}>
    {rows.map((r) => (
      <tr key={r.authority + r.band}>
        <td className={TD}>{band ? r.band : r.authority}</td>
        <td className={`${TD} whitespace-nowrap`}>{ft(r.front)}</td>
        <td className={`${TD} whitespace-nowrap`}>{r.rear_note ?? ft(r.rear)}</td>
        <td className={TD}>{ft(r.side)}{r.side && r.side_note ? `, ${r.side_note}` : ''}</td>
        <td className={TD}>{r.coverage ? `${r.coverage}%` : 'not in our table'}</td>
        <td className={TD}>{r.height ? `${r.height} ft` : 'not in our table'}</td>
        <td className={`${TD} min-w-56 text-slate-500`}>{r.url ? <a className="underline" href={r.url} rel="noopener noreferrer" target="_blank">{r.document}</a> : r.document}, {r.sources.join('; ')}</td>
      </tr>
    ))}
  </Table>
);

export const HouseSizePage: React.FC<{ slug: string }> = ({ slug }) => {
  const page = SIZE_PAGES.find((p) => p.slug === slug)!;
  const [h] = page.houses;
  return (
    <article>
      <Hero title={`${page.plot} house design`}>
        <p>
          {page.houses.length > 1 ? `${page.houses.length} finished designs` : 'A finished design'} for a {h.w} x {h.l} ft plot: floor plan (naksha), front elevation, 3D view, room sizes and cost.
        </p>
      </Hero>
      {page.houses.map((x, i) => <HouseBlock key={x.key} house={x} first={i === 0} />)}
      <Section title={`Setbacks for a ${page.plot} plot`} intro="The open space you must leave on each side. Your society can ask for more, so confirm with its office. DHA Lahore's figures include the boundary wall.">
        <RuleTable rows={rulesFor(h.marla, h.w, h.l)} />
        <p className="text-sm text-slate-500">All plot sizes are on the <Link to="/building-bylaws" className={LINK}>setback rules page</Link>.</p>
      </Section>
      <Start text={`Your ${page.plot} plot, with your own rooms`} />
      <OtherPages not={page.path} />
      <Stamp />
    </article>
  );
};

export const HouseDesignIndexPage: React.FC = () => (
  <article>
    <Hero title="House designs for Pakistani plots">
      <p>Pick your plot size. Each design has floor plans, a front elevation, a 3D view, room sizes and a cost estimate.</p>
    </Hero>
    <section className={`${WRAP} pb-10 grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3`}>
      {SIZE_PAGES.map((p, i) => (
        <Link key={p.path} to={p.path} className="group space-y-3 rounded-[10px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
          <img src={`/gallery/${p.houses[0].key}/3d_front_right.webp`} alt={`3D view of a ${p.plot} house design`} loading={i < 2 ? 'eager' : 'lazy'} className="aspect-[4/3] w-full rounded-[10px] object-cover" />
          <h2 className="text-xl font-medium text-ink-900 group-hover:underline underline-offset-4">{p.plot} house design</h2>
          <p className="text-sm text-slate-500">{p.houses[0].w} x {p.houses[0].l} ft, {p.houses[0].beds} bedrooms, about {crore(p.houses[0].cost.total)}</p>
        </Link>
      ))}
    </section>
    <Start text="Get one drawn for your own plot" />
    <OtherPages />
    <Stamp />
  </article>
);

export const FrontElevationPage: React.FC = () => (
  <article>
    <Hero title="Front elevation design">
      <p>House fronts in different styles. Each one is drawn from its own floor plan, so the windows, porch and balcony match the rooms behind them.</p>
    </Hero>
    {HOUSES.map((h, i) => (
      <section key={h.key} className={`${WRAP} py-6 space-y-4`}>
        <h2 className="font-display text-3xl text-ink-900">{h.style}: {h.plot}</h2>
        <div className="grid gap-6 md:grid-cols-2">
          <Picture src={`/gallery/${h.key}/elevation.webp`} alt={`${h.style} front elevation for a ${h.plot} house`} caption={`Front elevation, ${h.w} ft wide plot`} paper first={i === 0} />
          <Picture src={`/gallery/${h.key}/3d_front_right.webp`} alt={`${h.style} ${h.plot} house in 3D`} caption="The same front in 3D" />
        </div>
        <p className="text-sm"><Link to={pageOf(h).path} className={LINK}>See the full {h.plot} design</Link></p>
      </section>
    ))}
    <Start text="Choose a style for your own house" />
    <OtherPages not="/front-elevation-design" />
    <Stamp />
  </article>
);

/** A house map is what most people in Pakistan call a floor plan; the page answers that search with real ones. */
export const HouseMapPage: React.FC = () => (
  <article>
    <Hero title="House map for your plot, made online">
      <p>Write your plot size, your society and the rooms you need. ArchiCraft's AI reads it, and a planning engine draws the house map with room sizes, doors, windows and furniture.</p>
    </Hero>
    <Section title="House maps by plot size" intro="Ground floor maps from finished designs. Open one for all the room sizes, the first floor and the cost.">
      <div className="grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
        {SIZE_PAGES.map((p, i) => (
          <Link key={p.path} to={p.path} className="group space-y-3 rounded-[10px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
            <span className="flex h-80 items-center justify-center rounded-[10px] bg-white p-2">
              <img src={`/gallery/${p.houses[0].key}/plan.webp`} alt={`${p.plot} house map, ${p.houses[0].w} x ${p.houses[0].l} ft, ground floor`} loading={i < 2 ? 'eager' : 'lazy'} className="max-h-full max-w-full object-contain" />
            </span>
            <h3 className="text-xl font-medium text-ink-900 group-hover:underline underline-offset-4">{p.plot} house map</h3>
            <p className="text-sm text-slate-500">{p.houses[0].w} x {p.houses[0].l} ft, {p.houses[0].beds} bedrooms, {p.houses[0].covered_sqft.toLocaleString('en-US')} sq ft covered</p>
          </Link>
        ))}
      </div>
    </Section>
    <Section title="What you can tell it">
      <ul className="max-w-2xl list-disc space-y-3 pl-5 leading-relaxed text-slate-500">
        <li>Any plot size, with one, two or three storeys. Corner plots, plots with unequal sides, L-shaped and triangular plots too.</li>
        <li>Your own open space, such as 15 ft in front and 10 ft on the sides, when it is more than the rule asks.</li>
        <li>A small house on a large plot, with the rest kept as lawn.</li>
        <li>What you want in English or Roman Urdu, in one message or question by question in the interview.</li>
      </ul>
    </Section>
    <Section title="What comes with the map">
      <ul className="max-w-2xl list-disc space-y-3 pl-5 leading-relaxed text-slate-500">
        <li>The <Link to="/building-bylaws" className={LINK}>setback rules</Link> it was checked against.</li>
        <li>A <Link to="/front-elevation-design" className={LINK}>front elevation</Link> and a <Link to="/3d-house-design" className={LINK}>3D house</Link> that match the rooms.</li>
        <li>A <Link to="/house-construction-cost" className={LINK}>cost estimate</Link> in rupees, and a DXF drawing your architect can open.</li>
      </ul>
    </Section>
    <Start text="Make the map for your own plot" />
    <OtherPages not="/house-map" />
    <Stamp />
  </article>
);

export const House3dPage: React.FC = () => (
  <article>
    <Hero title="3D house design">
      <p>See the house from the street before you build it. Each model is built from its floor plan, so the porch, windows, stairs and roof are where the plan puts them.</p>
    </Hero>
    {HOUSES.map((h, i) => (
      <section key={h.key} className={`${WRAP} py-6 space-y-4`}>
        <h2 className="font-display text-3xl text-ink-900">{h.plot}, {h.style}</h2>
        <div className="grid gap-6 md:grid-cols-2">
          <Picture src={`/gallery/${h.key}/3d_front_right.webp`} alt={`3D ${h.plot} house design in ${h.style} style`} caption={`${h.w} x ${h.l} ft plot, ${h.place}`} first={i === 0} />
          <Picture src={`/gallery/${h.key}/3d_front_left.webp`} alt={`The same ${h.plot} house in 3D from the other corner`} caption="From the other corner" />
        </div>
        <p className="text-sm"><Link to={pageOf(h).path} className={LINK}>See the plan and cost of this house</Link></p>
      </section>
    ))}
    <Start text="Walk around your own house in 3D" />
    <OtherPages not="/3d-house-design" />
    <Stamp />
  </article>
);

export const CornerHousePage: React.FC = () => {
  const h = house('10mc');
  return (
    <article>
      <Hero title="Corner plot house design">
        <p>A {h.w} x {h.l} ft corner house with the link road on the left. That side stays open along its whole length, so the rooms on it get light and air.</p>
      </Hero>
      <HouseBlock house={h} first />
      <Section title="What changes on a corner plot">
        <ul className="max-w-2xl list-disc space-y-3 pl-5 leading-relaxed text-slate-500">
          <li>Two sides of the house face a road. This design keeps {ft(h.setbacks.front)} open in front and leaves the link-road side open as well.</li>
          <li>The open side can carry windows, a side gate or a second entrance.</li>
          <li>Ask your society for its corner-plot rule before you submit. Some have a separate figure for the second road.</li>
        </ul>
      </Section>
      <Section title="Setbacks for this plot size" intro="The general figures for the plot size. A corner plot can have its own.">
        <RuleTable rows={rulesFor(h.marla, h.w, h.l)} />
      </Section>
      <Start text="Design a house for your corner plot" />
      <OtherPages not="/corner-house-design" />
      <Stamp />
    </article>
  );
};

export const SingleStoreyPage: React.FC = () => {
  const h = house('10ms');
  const two = house('10m');
  return (
    <article>
      <Hero title="Single storey house design">
        <p>A {h.w} x {h.l} ft house with every room on the ground floor: {h.beds} bedrooms, lounge, drawing room, kitchen and car porch, and no stairs inside.</p>
      </Hero>
      <HouseBlock house={h} first />
      <Section title="One storey or two?" intro="Both houses are on a 35 x 65 ft plot. The prices are for different cities, so compare them only roughly.">
        <Table label="One storey and two storeys compared" head={['House', 'Bedrooms', 'Covered area', 'Prices from', 'Estimate']}>
          {[h, two].map((x) => (
            <tr key={x.key}>
              <td className={TD}><Link to={pageOf(x).path} className={LINK}>{x.floors.length > 1 ? 'Two storeys' : 'Single storey'}</Link></td>
              <td className={TD}>{x.beds}</td>
              <td className={`${TD} whitespace-nowrap`}>{x.covered_sqft.toLocaleString('en-US')} sq ft</td>
              <td className={TD}>{x.cost.city}</td>
              <td className={`${TD} whitespace-nowrap`}>{crore(x.cost.total)}</td>
            </tr>
          ))}
        </Table>
      </Section>
      <Start text="Plan your own single storey house" />
      <OtherPages not="/single-storey-house-design" />
      <Stamp />
    </article>
  );
};

const SCOPE: Record<string, string> = { grey: 'Grey structure', turnkey: 'Complete house', finishing: 'Finishing only', labour: 'Labour only' };

export const ConstructionCostPage: React.FC = () => {
  const cities = [...new Set(facts.builders.map((b) => b.city))];
  return (
    <article>
      <Hero title="House construction cost in Pakistan">
        <p>Two ways to judge a price: estimates measured from finished plans, and rates that builders print on their own websites.</p>
      </Hero>
      <Section title="Estimates from finished plans" intro={`Houses with a standard finish, priced on ${madeOn}.`}>
        <Table label="Cost of finished designs" head={['House', 'Covered area', 'Prices from', 'Grey structure and labour', 'Total', 'Per sq ft']}>
          {HOUSES.map((h) => (
            <tr key={h.key}>
              <td className={TD}><Link to={pageOf(h).path} className={LINK}>{h.plot}, {h.w} x {h.l} ft</Link></td>
              <td className={`${TD} whitespace-nowrap`}>{h.covered_sqft.toLocaleString('en-US')} sq ft</td>
              <td className={TD}>{h.cost.city}</td>
              <td className={`${TD} whitespace-nowrap`}>{crore(h.cost.grey + h.cost.labour)}</td>
              <td className={`${TD} whitespace-nowrap`}>{crore(h.cost.total)}</td>
              <td className={`${TD} whitespace-nowrap`}>{pkr(h.cost.per_sqft)}</td>
            </tr>
          ))}
        </Table>
      </Section>
      <Section title="Rates printed by builders" intro="Per square foot of covered area. We copied each rate from the builder's page, and it can change at any time.">
        {cities.map((city) => (
          <div key={city} className="space-y-3 pt-3">
            <h3 className="text-base font-medium text-ink-900">{city}</h3>
            <Table label={`Builders' rates in ${city}`} head={['Builder', 'Work', 'Plot size', 'Rate per sq ft', 'Date on the page']}>
              {facts.builders.filter((b) => b.city === city).map((b, i) => (
                <tr key={i}>
                  <td className={TD}><a href={b.url} target="_blank" rel="nofollow noopener noreferrer" className={LINK}>{b.builder}</a></td>
                  <td className={TD}>{SCOPE[b.scope] ?? b.scope}{b.tier ? `, ${b.tier}` : ''}</td>
                  <td className={TD}>{plotRange(b.min_marla, b.max_marla)}</td>
                  <td className={`${TD} whitespace-nowrap tabular-nums`}>{b.low === b.high ? pkr(b.low!) : `${pkr(b.low!)} to ${b.high!.toLocaleString('en-US')}`}</td>
                  <td className={`${TD} whitespace-nowrap`}>{b.date}</td>
                </tr>
              ))}
            </Table>
          </div>
        ))}
      </Section>
      <Start text="Get an estimate for your own plan" />
      <OtherPages not="/house-construction-cost" />
      <Stamp />
    </article>
  );
};

export const BylawsPage: React.FC = () => {
  const authorities = [...new Set(RULES.map((r) => r.authority))];
  return (
    <article>
      <Hero title="House setback rules">
        <p>The open space to leave at the front, rear and sides of a house. Each row names the clause and page it was read from.</p>
        <p>Rules change. Ask your authority for the latest copy before you submit a plan.</p>
      </Hero>
      {authorities.map((a) => {
        const rows = RULES.filter((r) => r.authority === a && r.front !== undefined);
        const all = RULES.find((r) => r.authority === a && r.band === 'all residential');
        // LDA and FDA print the open spaces and the covered area in two tables with different plot sizes
        const split = a.startsWith('LDA') || a.startsWith('FDA');
        const joined = rows.map((r) => {
          if (split) return { ...r, coverage: undefined, height: undefined };
          return { ...r, height: r.height ?? all?.height, sources: [...r.sources, ...(all?.sources ?? [])] };
        });
        return (
          <Section key={a} title={a} intro={all?.storeys ? `At most ${all.storeys} storeys above any basement.` : undefined}>
            {split ? (
              <>
                <Table label={`${a} setbacks`} head={['Plot', 'Front', 'Rear', 'Side', 'Source']}>
                  {joined.map((r) => (
                    <tr key={r.band}><td className={TD}>{r.band}</td><td className={TD}>{ft(r.front)}</td><td className={TD}>{ft(r.rear)}</td><td className={TD}>{ft(r.side)}{r.side && r.side_note ? `, ${r.side_note}` : ''}</td><td className={`${TD} min-w-56 text-slate-500`}>{r.document}, clause 2.2.1, page {a.startsWith('LDA') ? 12 : 20}</td></tr>
                  ))}
                </Table>
                <Table label={`${a} covered area and height`} head={['Plot', 'Covered area', 'Storeys', 'Height', 'Source']}>
                  {RULES.filter((r) => r.authority === a && r.coverage !== undefined).sort((x, y) => (x.marla[0] ?? 0) - (y.marla[0] ?? 0)).map((r) => (
                    <tr key={r.band}><td className={TD}>{r.band}</td><td className={TD}>{r.coverage}%</td><td className={TD}>{r.storeys}</td><td className={TD}>{r.height} ft</td><td className={`${TD} min-w-56 text-slate-500`}>{r.document}, clause 2.2.3, page {a.startsWith('LDA') ? 13 : r.band.startsWith('2 Kanal') ? 21 : 20}</td></tr>
                  ))}
                </Table>
                <p className="text-sm text-slate-500">These rows are for approved housing schemes.</p>
              </>
            ) : <RuleTable rows={joined} band />}
            {a === 'FDA Faisalabad' && <p className="text-sm text-slate-500">The file on FDA's website is marked draft, so confirm it with FDA.</p>}
            {a === 'Karachi (SBCA)' && <p className="text-sm text-slate-500">From SBCA's table of June 2023, by plot size in square yards. The second floor on plots up to 399 sq yd needs additional charges. Old city areas, cantonments and private towns have their own tables.</p>}
            {a === 'DHA Gujranwala' && <p className="text-sm text-slate-500">These regulations give no covered area percentage: the open spaces decide it.</p>}
            {a === 'DHA Quetta' && <p className="text-sm text-slate-500">Covered area includes the car porch.</p>}
            {a === 'PDA Peshawar' && <p className="text-sm text-slate-500">These rows are for approved schemes and societies. A marla is 272.25 sq ft here. "None" means the table names no open space there; a setback on a main road can still apply.</p>}
            {a === 'DHA Peshawar' && <p className="text-sm text-slate-500">Covered area includes the car porch. Our copy has no day and month on its notification, so confirm it with DHA Peshawar.</p>}
            {a === 'Quetta' && <p className="text-sm text-slate-500">These are the rules of the Government of Balochistan. QDA may have its own rules in its schemes, so confirm with QDA.</p>}
          </Section>
        );
      })}
      <Section title="CDA, RDA and Bahria Town" intro="We use these rules inside the design tool too. They are not printed here because our copies are old or still need checking against the official documents." />
      <Start text="Check a plan against your society" />
      <OtherPages not="/building-bylaws" />
      <Stamp />
    </article>
  );
};

export const NakshaPage: React.FC = () => (
  <article lang="ur-Latn">
    <Hero title="Ghar ka naksha">
      <p>Plot ka size, society aur kamray batayein. System naksha, front elevation, 3D ghar aur kharchay ka andaza bana deta hai.</p>
    </Hero>
    <Section title="Apna plot size chunein" intro="Har size ka naksha kamron ke size aur kharchay ke sath.">
      <div className="grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
        {SIZE_PAGES.map((p, i) => (
          <Link key={p.path} to={p.path} className="group space-y-3 rounded-[10px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
            <span className="flex h-80 items-center justify-center rounded-[10px] bg-white p-2">
              <img src={`/gallery/${p.houses[0].key}/plan.webp`} alt={`${p.plot} ghar ka naksha, ground floor`} loading={i < 2 ? 'eager' : 'lazy'} className="max-h-full max-w-full object-contain" />
            </span>
            <h3 className="text-xl font-medium text-ink-900 group-hover:underline underline-offset-4">{p.plot} ghar ka naksha</h3>
            <p className="text-sm text-slate-500">{p.houses[0].w} x {p.houses[0].l} ft, {p.houses[0].beds} bedroom, takreeban {crore(p.houses[0].cost.total)}</p>
          </Link>
        ))}
      </div>
    </Section>
    <Section title="Naksha kaise banta hai">
      <ol className="max-w-2xl list-decimal space-y-3 pl-5 leading-relaxed text-slate-500">
        <li>Account banayein aur plot ka size likhein, misal ke taur par 25x45.</li>
        <li>Interview mein society, kamray, gari ki jagah aur budget batayein. Roman Urdu mein bhi likh sakte hain.</li>
        <li>Naksha, elevation aur 3D dekhein, phir jo pasand na aaye woh tabdeel karwayein.</li>
      </ol>
      <p className="max-w-2xl leading-relaxed text-slate-500">Tameer se pehle licensed architect aur structural engineer se drawings check aur stamp karwana zaroori hai.</p>
    </Section>
    <Start text="Apne plot ka naksha banayein" button="Naksha shuru karein" />
    <OtherPages not="/ghar-ka-naksha" />
  </article>
);
