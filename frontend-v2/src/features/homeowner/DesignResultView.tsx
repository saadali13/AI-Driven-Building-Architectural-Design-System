import React, { Suspense, lazy, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, Download, ExternalLink, Minus, RotateCcw, Share2, Wand2 } from 'lucide-react';
import { getDesignStyle, getDesignTitle } from './projectHelpers';
import { Button } from '../../design-system';
import { formatPKRWithUnit } from '../../domain/currency';
import { formatConceptLabel } from './LayoutOptionsPicker';

/**
 * The finished design: one large view (3D house, front elevation, plans), what was asked and what was built, room
 * sizes, cost. Everything shown is read from the design itself.
 */

const House3DViewer = lazy(() => import('../../components/architectural/House3DViewer'));
const OUTSIDE = new Set(['outdoor', 'lawn', 'open', 'void', 'ots', 'pool', 'terrace', 'garden', 'balcony']);

interface View {
  id: string;
  label: string;
  src?: string;
  paper?: boolean;
}

export interface DesignResultViewProps {
  design: any;
  projectId: string;
  readOnly: boolean;
  busy: boolean;
  onRefine: () => void;
  onNewVariation: () => void;
  onShare: () => void;
  /** other layouts for the same brief */
  children?: React.ReactNode;
}

function viewsOf(d: any): View[] {
  const im = d.images || {};
  const v: View[] = [];
  if (d.scene3d_url) v.push({ id: '3d', label: '3D house' });
  const add = (id: string, label: string, src?: string, paper = true) => src && v.push({ id, label, src, paper });
  add('elevation', 'Front elevation', im.elevation);
  add('ground', 'Ground floor', im.ground_furnishing || im.ground);
  add('first', 'First floor', im.first_furnishing || im.first);
  add('second', 'Second floor', im.second_furnishing || im.second);
  add('roof', 'Roof', im.rooftop_plan || im.rooftop);
  add('right', 'From the right', im.view3d_front_right, false);
  add('left', 'From the left', im.view3d_front_left, false);
  add('side', 'Side elevation', im.elevation_side);
  return v;
}

const Fact: React.FC<{ k: string; v?: React.ReactNode }> = ({ k, v }) =>
  v ? (
    <div className="flex items-baseline justify-between gap-4 py-2.5">
      <dt className="text-sm text-[var(--muted)]">{k}</dt>
      <dd className="text-right text-sm font-medium tabular-nums text-ink-900">{v}</dd>
    </div>
  ) : null;

export const DesignResultView: React.FC<DesignResultViewProps> = ({ design, projectId, readOnly, busy, onRefine, onNewVariation, onShare, children }) => {
  const views = useMemo(() => viewsOf(design), [design]);
  const [viewId, setViewId] = useState(views[0]?.id || '');
  const view = views.find((v) => v.id === viewId) || views[0];
  const [floorLv, setFloorLv] = useState(0);

  const floors: any[] = Array.isArray(design.floors_detail) ? design.floors_detail : [];
  const storeys = Number(design.layout_json?.storeys || design.storeys) || Math.max(1, floors.filter((f) => !/roof/i.test(f.name || '')).length);
  const rooms = floors.flatMap((f) => f.rooms || []);
  const beds = Number(design.bedrooms) || rooms.filter((r: any) => r.category === 'bedroom' && !/SERVANT/i.test(String(r.name))).length;
  const baths = Number(design.bathrooms) || rooms.filter((r: any) => r.category === 'bath').length;
  const w = design.plot?.width_ft || design.plot_width_ft, l = design.plot?.length_ft || design.plot_length_ft;
  const marla = design.plot?.marla || design.reading?.plot?.marla;
  const cost = design.design_cost?.summary;
  const rules = design.rules_applied || design.layout_json?.rules_applied;
  const ruleItems: any[] = Array.isArray(rules?.items) ? rules.items : [];
  const asked: any[] = Array.isArray(design.requirements_report) ? design.requirements_report : [];
  const met = asked.filter((r) => r.met !== false && r.status !== 'NOT_DESIGNED').length;
  const floor = floors.find((f) => f.level === floorLv) || floors[0];
  const inside = (floor?.rooms || []).filter((r: any) => !OUTSIDE.has(r.category));
  const styleName = getDesignStyle(design);
  const title = getDesignTitle(design);
  const ws = `/app/homeowner/workspace/${encodeURIComponent(projectId)}`;
  const parts = cost
    ? [
        { k: 'Grey structure', v: cost.grey_structure_materials_pkr },
        { k: 'Finishing', v: cost.finishing_pkr },
        { k: 'Labour', v: cost.labour_pkr },
        { k: `Contingency, ${cost.contingency_pct ?? 5}%`, v: cost.contingency_pkr },
      ].filter((x) => Number(x.v) > 0)
    : [];
  const most = Math.max(1, ...parts.map((p) => Number(p.v)));

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1.5">
          <h2 className="text-2xl font-semibold leading-tight text-ink-900 sm:text-3xl">{title}</h2>
          <p className="text-[15px] text-[var(--text-2)]">
            {[w && l ? `${w} × ${l} ft plot${marla ? ` (${Math.round(marla * 10) / 10} marla)` : ''}` : '', styleName, `${storeys} floor${storeys > 1 ? 's' : ''}`, beds ? `${beds} bedrooms` : '', baths ? `${baths} baths` : '']
              .filter(Boolean)
              .join(', ')}
            {design.concept && design.concept.id !== 'classic' && <span data-testid="result-concept-badge">, {formatConceptLabel(design.concept).toLowerCase()}</span>}
            {`. Version ${design.version || 1}.`}
          </p>
          {readOnly && <p className="text-sm text-[var(--warning)]">Shared with you, view only.</p>}
        </div>
        <div className="flex w-full flex-wrap gap-2 sm:w-auto">
          {!readOnly && (
            <>
              <Button onClick={onRefine} disabled={busy} className="flex-1 whitespace-nowrap sm:flex-none" leftIcon={<Wand2 className="h-4 w-4" />}>{busy ? 'Updating' : 'Edit design'}</Button>
              <Button variant="secondary" onClick={onNewVariation} disabled={busy} className="flex-1 whitespace-nowrap sm:flex-none" leftIcon={<RotateCcw className="h-4 w-4" />}>New design</Button>
              <Button variant="secondary" onClick={onShare} className="flex-1 whitespace-nowrap sm:flex-none" leftIcon={<Share2 className="h-4 w-4" />}>Share</Button>
            </>
          )}
        </div>
      </header>

      <section aria-label="Drawings and 3D" className="overflow-hidden rounded-[14px] border border-line bg-surface">
        <div role="tablist" aria-label="Views" className="flex gap-1 overflow-x-auto border-b border-line p-2 [scrollbar-width:none]">
          {views.map((v) => (
            <button
              key={v.id}
              role="tab"
              type="button"
              aria-selected={v.id === view?.id}
              onClick={() => setViewId(v.id)}
              className={`min-h-11 shrink-0 cursor-pointer whitespace-nowrap rounded-[8px] px-4 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                v.id === view?.id ? 'bg-accent text-[var(--on-accent)]' : 'text-[var(--text-2)] hover:bg-[var(--surface-2)] hover:text-ink-900'
              }`}
            >
              {v.label}
            </button>
          ))}
        </div>
        {view?.id === '3d' ? (
          <div className="p-2 sm:p-3">
            <Suspense fallback={<div className="grid h-[56vh] place-items-center text-sm text-[var(--muted)]">Building the 3D house</div>}>
              <House3DViewer sceneUrl={design.scene3d_url} brief={design.brief} height={600} />
            </Suspense>
          </div>
        ) : view?.src ? (
          <a href={view.src} target="_blank" rel="noreferrer" title="Open full size" className={`block ${view.paper ? 'bg-[#F8F6F1]' : 'bg-[var(--bg)]'}`}>
            <img src={view.src} alt={view.label} className={`mx-auto block w-auto max-w-full object-contain ${view.paper ? 'max-h-[82vh] p-2 sm:p-4' : 'max-h-[78vh]'}`} />
          </a>
        ) : (
          <p className="p-8 text-sm text-[var(--muted)]">No drawing was returned for this view.</p>
        )}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3">
          <p className="text-sm text-[var(--text-2)]">Plans, elevation and 3D come from one model, so they always agree.</p>
          <Link to={ws} className="inline-flex min-h-10 items-center gap-2 rounded-[8px] border border-line px-4 text-sm font-medium text-ink-900 transition-colors hover:border-[var(--muted)]">
            <Download className="h-4 w-4" /> DXF, PDF and workspace <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        </div>
      </section>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          {asked.length > 0 && (
            <section className="rounded-[14px] border border-line bg-surface p-5" aria-labelledby="asked-h">
              <h3 id="asked-h" className="text-lg font-semibold text-ink-900">What you asked for</h3>
              <p className="mt-1 text-sm text-[var(--text-2)]">{met} of {asked.length} are in this design.</p>
              <ul className="mt-4 grid gap-x-6 gap-y-2.5 sm:grid-cols-2">
                {asked.map((r, i) => {
                  const ok = r.met !== false && r.status !== 'NOT_DESIGNED';
                  const t = String(r.asked || '').replace(/\(s\)/g, r.need === 1 ? '' : 's');
                  return (
                    <li key={i} className="flex gap-2.5 text-[15px] text-ink-900">
                      {ok ? <Check className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-label="Included" /> : <Minus className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" aria-label="Not included" />}
                      <span>{t.charAt(0).toUpperCase() + t.slice(1)}{!ok && <span className="text-[var(--warning)]">, not in this design</span>}
                        {!ok && r.note && <span className="block text-sm text-[var(--text-2)]">{r.note}</span>}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </section>
          )}

          {floor && inside.length > 0 && (
            <section className="rounded-[14px] border border-line bg-surface p-5" aria-labelledby="rooms-h">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 id="rooms-h" className="text-lg font-semibold text-ink-900">Room sizes</h3>
                <div className="flex gap-1" role="group" aria-label="Floor">
                  {floors.map((f) => (
                    <button
                      key={f.level}
                      type="button"
                      aria-pressed={f.level === floor.level}
                      onClick={() => setFloorLv(f.level)}
                      className={`min-h-10 cursor-pointer rounded-[8px] px-3 text-sm font-medium ${f.level === floor.level ? 'bg-[var(--surface-2)] text-ink-900' : 'text-[var(--muted)] hover:text-ink-900'}`}
                    >
                      {String(f.name || '').charAt(0) + String(f.name || '').slice(1).toLowerCase().replace(' floor', '')}
                    </button>
                  ))}
                </div>
              </div>
              <ul className="mt-3 divide-y divide-[var(--border)]">
                {inside.map((r: any) => (
                  <li key={r.id} className="grid grid-cols-[1fr_auto_4.5rem] items-baseline gap-3 py-2.5 text-[15px]">
                    <span className="text-ink-900">{String(r.name).charAt(0) + String(r.name).slice(1).toLowerCase()}</span>
                    <span className="tabular-nums text-[var(--text-2)]">{r.dimensions_ft}</span>
                    <span className="text-right tabular-nums text-[var(--muted)]">{Math.round(r.area_sqft)} sq ft</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <aside className="space-y-6">
          {cost && (
            <section className="rounded-[14px] border border-line bg-surface p-5" aria-labelledby="cost-h">
              <h3 id="cost-h" className="text-lg font-semibold text-ink-900">What it costs to build</h3>
              <p className="mt-2 text-3xl font-semibold tabular-nums text-ink-900">{formatPKRWithUnit(cost.grand_total_pkr)}</p>
              <p className="text-sm text-[var(--text-2)]">
                {Math.round(cost.covered_sqft).toLocaleString('en-PK')} sq ft covered, Rs {Number(cost.per_sqft_pkr || 0).toLocaleString('en-PK')} per sq ft
              </p>
              <ul className="mt-4 space-y-3">
                {parts.map((p) => (
                  <li key={p.k} className="space-y-1.5">
                    <div className="flex justify-between gap-3 text-sm">
                      <span className="text-[var(--text-2)]">{p.k}</span>
                      <span className="tabular-nums text-ink-900">{formatPKRWithUnit(p.v)}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-[var(--surface-2)]"><div className="h-full rounded-full bg-[var(--accent-2)]" style={{ width: `${(Number(p.v) / most) * 100}%` }} /></div>
                  </li>
                ))}
              </ul>
              <Link to={`${ws}?tab=cost`} className="mt-4 inline-flex min-h-10 items-center text-sm font-medium text-ink-900 underline underline-offset-4">Full bill of quantities</Link>
            </section>
          )}

          <section className="rounded-[14px] border border-line bg-surface p-5" aria-labelledby="rules-h">
            <h3 id="rules-h" className="text-lg font-semibold text-ink-900">Bylaws applied</h3>
            <p className="mt-1 text-sm text-[var(--text-2)]">{rules?.authority_name || design.reading?.authority_name || 'The authority in your brief'}</p>
            <dl className="mt-2 divide-y divide-[var(--border)]">
              {ruleItems.slice(0, 6).map((r, i) => (
                <Fact key={i} k={r.label || r.rule} v={<>{r.value}{r.met === false && <span className="text-[var(--warning)]"> not met</span>}{r.note && <span className="block text-[var(--muted)]">{r.design}. {r.note}</span>}</>} />
              ))}
            </dl>
            <Link to={ws} className="mt-3 inline-flex min-h-10 items-center text-sm font-medium text-ink-900 underline underline-offset-4">See each clause</Link>
          </section>

          <p className="px-1 text-sm leading-relaxed text-[var(--muted)]">
            Before you build, a PCATP-registered architect and a structural engineer must check, complete and stamp these drawings for your authority.
          </p>
        </aside>
      </div>

      {children}
    </div>
  );
};
