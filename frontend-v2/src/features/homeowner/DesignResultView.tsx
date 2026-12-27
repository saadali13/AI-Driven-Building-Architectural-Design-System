import React, { Suspense, lazy, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Box, Building2, Check, ChevronDown, Download, ExternalLink, FileText, LayoutPanelTop, Loader2, Minus, Paintbrush, RotateCcw, Share2, Wand2 } from 'lucide-react';
import * as Dropdown from '@radix-ui/react-dropdown-menu';
import { apiService } from '../../services/apiService';
import { isUpgradeError } from '../../services/upgrade';
import { getDesignStyle, getDesignTitle } from './projectHelpers';
import { Button } from '../../design-system';
import { formatPKRWithUnit } from '../../domain/currency';
import { formatConceptLabel } from './LayoutOptionsPicker';

/**
 * The finished design: the floor plans first, then the front elevation and the 3D house one press away, what was asked and what was built, room
 * sizes, cost. Everything shown is read from the design itself.
 */

const House3DViewer = lazy(() => import('../../components/architectural/House3DViewer'));
const FloorPlan2DViewer = lazy(() => import('../workspace/FloorPlan2DViewer').then((m) => ({ default: m.FloorPlan2DViewer })));
const OUTSIDE = new Set(['outdoor', 'lawn', 'open', 'void', 'ots', 'pool', 'terrace', 'garden', 'balcony']);

type Tab = 'plans' | 'elevation' | '3d';
const TABS: { id: Tab; label: string; Icon: typeof Box }[] = [
  { id: 'plans', label: 'Floor plans', Icon: LayoutPanelTop },
  { id: 'elevation', label: 'Front elevation', Icon: Building2 },
  { id: '3d', label: '3D model', Icon: Box },
];
const FILES: { id: 'pdf' | 'dxf' | 'svg' | 'png'; label: string; hint: string }[] = [
  { id: 'pdf', label: 'PDF drawing set', hint: 'To print or send' },
  { id: 'dxf', label: 'DXF for AutoCAD', hint: 'For your architect' },
  { id: 'svg', label: 'SVG plan', hint: 'Sharp at any size' },
  { id: 'png', label: 'PNG picture', hint: 'For WhatsApp' },
];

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

const Waiting: React.FC<{ text: string }> = ({ text }) => <div className="grid h-[52vh] place-items-center p-6 text-center text-sm text-[var(--muted)]">{text}</div>;

const Fact: React.FC<{ k: string; v?: React.ReactNode }> = ({ k, v }) =>
  v ? (
    <div className="flex items-baseline justify-between gap-4 py-2.5">
      <dt className="text-sm text-[var(--muted)]">{k}</dt>
      <dd className="text-right text-sm font-medium tabular-nums text-ink-900">{v}</dd>
    </div>
  ) : null;

export const DesignResultView: React.FC<DesignResultViewProps> = ({ design, projectId, readOnly, busy, onRefine, onNewVariation, onShare, children }) => {
  const [tab, setTab] = useState<Tab>('plans');
  /** the 3D house is drawn when it is first asked for, and then kept: coming back to it is instant */
  const [seen3d, setSeen3d] = useState(false);
  const im = design.images || {};
  const fronts = useMemo(
    () => [
      { id: 'front', label: 'Front', src: im.elevation as string | undefined },
      { id: 'side', label: 'Side road', src: im.elevation_side as string | undefined },
      { id: 'right', label: 'Picture from the right', src: im.view3d_front_right as string | undefined },
      { id: 'left', label: 'Picture from the left', src: im.view3d_front_left as string | undefined },
    ].filter((v) => v.src),
    [im.elevation, im.elevation_side, im.view3d_front_right, im.view3d_front_left]
  );
  const [frontId, setFrontId] = useState('front');
  const front = fronts.find((v) => v.id === frontId) || fronts[0];
  const [saving, setSaving] = useState<string | null>(null);
  const [fileNote, setFileNote] = useState<{ ok: boolean; text: string } | null>(null);
  const save = async (format: (typeof FILES)[number]['id']) => {
    setSaving(format);
    setFileNote(null);
    try {
      const { blob, filename } = await apiService.exportFile(format, { project_id: design.project_id || projectId });
      const url = URL.createObjectURL(blob), a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 10000);
      setFileNote({ ok: true, text: `${filename} is in your downloads.` });
    } catch (e: any) {
      if (!isUpgradeError(e)) setFileNote({ ok: false, text: e?.message || 'The file could not be made. Please try again.' });
    } finally {
      setSaving(null);
    }
  };
  const [floorLv, setFloorLv] = useState(0);

  const floors: any[] = Array.isArray(design.floors_detail) ? design.floors_detail : [];
  const storeys = Number(design.layout_json?.storeys || design.storeys) || Math.max(1, floors.filter((f) => !f.roof && !/roof/i.test(f.name || '')).length);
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
              <Button variant="secondary" onClick={onNewVariation} disabled={busy} className="flex-1 whitespace-nowrap sm:flex-none" leftIcon={<RotateCcw className="h-4 w-4" />}>Another layout</Button>
              <Button variant="secondary" onClick={onShare} className="flex-1 whitespace-nowrap sm:flex-none" leftIcon={<Share2 className="h-4 w-4" />}>Share</Button>
            </>
          )}
          <Dropdown.Root>
            <Dropdown.Trigger asChild>
              <Button variant="secondary" disabled={saving !== null} className="flex-1 whitespace-nowrap sm:flex-none" leftIcon={saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />} rightIcon={<ChevronDown className="h-4 w-4" />}>
                {saving ? `Making ${saving.toUpperCase()}` : 'Download'}
              </Button>
            </Dropdown.Trigger>
            <Dropdown.Portal>
              <Dropdown.Content align="end" sideOffset={6} className="z-50 min-w-[230px] rounded-[12px] border border-line bg-surface p-1.5 shadow-[var(--shadow-panel)]">
                {FILES.map((f) => (
                  <Dropdown.Item key={f.id} onSelect={() => void save(f.id)} className="flex min-h-11 cursor-pointer items-center gap-3 rounded-[8px] px-3 outline-none data-[highlighted]:bg-[var(--surface-2)]">
                    <FileText className="h-4 w-4 text-accent" />
                    <span><span className="block text-sm font-medium text-ink-900">{f.label}</span><span className="block text-xs text-[var(--muted)]">{f.hint}</span></span>
                  </Dropdown.Item>
                ))}
              </Dropdown.Content>
            </Dropdown.Portal>
          </Dropdown.Root>
        </div>
      </header>
      {fileNote && <p role={fileNote.ok ? 'status' : 'alert'} className={`text-sm ${fileNote.ok ? 'text-[var(--text-2)]' : 'text-danger'}`}>{fileNote.text}</p>}

      <section aria-label="Drawings and 3D" className="overflow-hidden rounded-[14px] border border-line bg-surface">
        <div role="tablist" aria-label="Views" className="grid grid-cols-3 gap-1 border-b border-line p-1.5 sm:p-2">
          {TABS.map(({ id, label, Icon }) => (
            <button
              key={id}
              id={`view-${id}`}
              role="tab"
              type="button"
              aria-selected={tab === id}
              aria-controls="view-panel"
              onClick={() => { setTab(id); if (id === '3d') setSeen3d(true); }}
              className={`flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-[10px] px-2 text-[13px] font-semibold leading-tight transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent sm:text-[15px] ${
                tab === id ? 'bg-accent text-[var(--on-accent)]' : 'text-[var(--text-2)] hover:bg-[var(--surface-2)] hover:text-ink-900'
              }`}
            >
              <Icon className="hidden h-4 w-4 sm:block" aria-hidden="true" />
              {label}
            </button>
          ))}
        </div>
        <div id="view-panel" role="tabpanel" aria-labelledby={`view-${tab}`}>
          {tab === 'plans' && (
            <Suspense fallback={<Waiting text="Opening the floor plans" />}>
              <FloorPlan2DViewer design={design} version={design.version || 1} projectId={projectId} readOnly={readOnly} onSwitchTo3D={() => { setTab('3d'); setSeen3d(true); }} />
            </Suspense>
          )}
          {tab === 'elevation' && (front ? (
            <div>
              <div className="flex flex-wrap items-center gap-1.5 border-b border-line px-3 py-2">
                {fronts.length > 1 && fronts.map((v) => (
                  <button key={v.id} type="button" aria-pressed={v.id === front.id} onClick={() => setFrontId(v.id)}
                    className={`min-h-10 cursor-pointer rounded-[8px] px-3 text-sm font-medium ${v.id === front.id ? 'bg-[var(--surface-2)] text-ink-900' : 'text-[var(--muted)] hover:text-ink-900'}`}>
                    {v.label}
                  </button>
                ))}
                <span className="ml-auto flex flex-wrap gap-1.5">
                  {!readOnly && (
                    <Link to={`${ws}?tab=elevation`} className="inline-flex min-h-10 items-center gap-2 rounded-[8px] border border-line px-3 text-sm font-medium text-ink-900 hover:border-[var(--muted)]"><Paintbrush className="h-4 w-4" /> Change the front</Link>
                  )}
                  <a href={front.src} target="_blank" rel="noreferrer" className="inline-flex min-h-10 items-center gap-2 rounded-[8px] border border-line px-3 text-sm font-medium text-ink-900 hover:border-[var(--muted)]"><ExternalLink className="h-4 w-4" /> Full size</a>
                </span>
              </div>
              <div className="bg-[#F8F6F1]">
                <img src={front.src} alt={front.label === 'Front' ? 'Front elevation' : front.label} className="mx-auto block max-h-[78vh] w-auto max-w-full object-contain" />
              </div>
            </div>
          ) : <Waiting text="No elevation was returned for this design." />)}
          {seen3d && (
            <div className={tab === '3d' ? 'p-2 sm:p-3' : 'hidden'}>
              {design.scene3d_url ? (
                <Suspense fallback={<Waiting text="Building the 3D house" />}>
                  <House3DViewer sceneUrl={design.scene3d_url} brief={design.brief} height={640} active={tab === '3d'} />
                </Suspense>
              ) : <Waiting text="No 3D model was returned for this design." />}
            </div>
          )}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3">
          <p className="text-sm text-[var(--text-2)]">Plans, elevation and 3D come from one model, so they always agree.</p>
          <Link to={ws} className="inline-flex min-h-10 items-center gap-2 rounded-[8px] border border-line px-4 text-sm font-medium text-ink-900 transition-colors hover:border-[var(--muted)]">
            Open the workspace <ExternalLink className="h-3.5 w-3.5" />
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
            <Link to={`${ws}?tab=rag`} className="mt-3 inline-flex min-h-10 items-center text-sm font-medium text-ink-900 underline underline-offset-4">See each clause</Link>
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
