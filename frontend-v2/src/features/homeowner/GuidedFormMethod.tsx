import React, { useMemo, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, ChevronDown, Info, Search, Sparkles } from 'lucide-react';
import { Button, Card, Input, Select, Stepper } from '../../design-system';
import { REFERENCE_PLOT_PRESETS, formatDimensionsFtIn } from '../../domain/units';
import { PlotImageDetails } from './PlotImageCard';
import { CITIES, CITY_OPTIONS } from './briefText';

interface GuidedFormMethodProps {
  initialPreset?: string | null;
  busy?: boolean;
  appliedPlot?: { details: PlotImageDetails; seq: number } | null;
  onCompilePrompt: (prompt: string, budgetTier: 'economy' | 'standard' | 'luxury') => void;
}


/** The authorities of the shared list that belong to a city, the city's own first. */
const CITY_AUTHORITIES: Record<string, string[]> = {
  islamabad: ['cda', 'dha-isb', 'bahria'],
  rawalpindi: ['rda', 'dha-isb', 'bahria'],
  lahore: ['lda', 'dha-lhr'],
  karachi: ['kda', 'dha-khi', 'bahria-khi'],
  peshawar: ['pda'],
  quetta: ['qda'],
};
const authoritiesOf = (city: string) =>
  (CITY_AUTHORITIES[city.trim().toLowerCase()] || []).map((id) => CITIES.find((c) => c.id === id)!);

const CITIES_LIST = [
  'Islamabad',
  'Lahore',
  'Rawalpindi',
  'Karachi',
  'Peshawar',
  'Multan',
  'Faisalabad',
  'Quetta',
  'Gujranwala',
  'Sialkot',
  'Bahawalpur',
  'Abbottabad',
  'Sargodha',
  'Hyderabad',
];

/** Room size norms from data/d8_room_norms/room_norms.jsonl */
interface RoomNormSpec {
  key: 'master_bedroom' | 'bedroom' | 'kitchen' | 'bathroom' | 'drawing' | 'lounge' | 'car_porch';
  label: string;
  promptKeyword: string;
  minW: number;
  minL: number;
  minArea: number;
  typW: number;
  typL: number;
  note: string;
}

const D8_ROOM_NORMS: RoomNormSpec[] = [
  {
    key: 'master_bedroom',
    label: 'Master Bedroom',
    promptKeyword: 'master bedroom',
    minW: 10,
    minL: 12,
    minArea: 120,
    typW: 12,
    typL: 12,
    note: 'Min 10×12 ft (120 sq ft) · Typical 12×12 ft',
  },
  {
    key: 'bedroom',
    label: 'Other Bedrooms',
    promptKeyword: 'all other bedrooms',
    minW: 9,
    minL: 10,
    minArea: 90,
    typW: 10,
    typL: 12,
    note: 'Min 9×10 ft (90 sq ft) · Typical 10×12 ft',
  },
  {
    key: 'kitchen',
    label: 'Main Kitchen',
    promptKeyword: 'kitchen',
    minW: 6,
    minL: 10,
    minArea: 60,
    typW: 8,
    typL: 10,
    note: 'Min 6×10 ft (60 sq ft) · Typical 8×10 ft',
  },
  {
    key: 'bathroom',
    label: 'Bathrooms',
    promptKeyword: 'each bathroom',
    minW: 5,
    minL: 6,
    minArea: 30,
    typW: 6,
    typL: 8,
    note: 'Min 5×6 ft (30 sq ft) · Typical 6×8 ft',
  },
  {
    key: 'drawing',
    label: 'Drawing Room',
    promptKeyword: 'drawing room',
    minW: 12,
    minL: 12.5,
    minArea: 150,
    typW: 12,
    typL: 14,
    note: 'Min 150 sq ft · Typical 12×14 ft',
  },
  {
    key: 'lounge',
    label: 'TV Lounge',
    promptKeyword: 'lounge',
    minW: 12,
    minL: 12.5,
    minArea: 150,
    typW: 14,
    typL: 14,
    note: 'Min 150 sq ft · Typical 14×14 ft',
  },
  {
    key: 'car_porch',
    label: 'Car Porch',
    promptKeyword: 'car porch',
    minW: 10,
    minL: 12,
    minArea: 120,
    typW: 10,
    typL: 16,
    note: 'Min 10×12 ft (120 sq ft) · Typical 10×16 ft',
  },
];

const sideError = (typed: string, min: number, max: number): string | undefined => {
  const n = Number(typed);
  if (!typed.trim() || !Number.isFinite(n)) return `Enter a number from ${min} to ${max} ft.`;
  return n < min || n > max ? `Must be from ${min} to ${max} ft.` : undefined;
};

const STEPS = ['Plot', 'Building', 'Rooms', 'Room Sizes', 'Style', 'Additional', 'Review'];

export const GuidedFormMethod: React.FC<GuidedFormMethodProps> = ({
  initialPreset,
  busy = false,
  appliedPlot,
  onCompilePrompt,
}) => {
  const matchedPreset = REFERENCE_PLOT_PRESETS.find((p) => p.id === initialPreset);
  const pd = appliedPlot?.details;
  const pdWidth = pd && Number.isFinite(Number(pd.width_ft)) && Number(pd.width_ft) > 0 ? Number(pd.width_ft) : null;
  const pdLength = pd && Number.isFinite(Number(pd.length_ft)) && Number(pd.length_ft) > 0 ? Number(pd.length_ft) : null;
  const pdCity = pd?.city?.trim()
    ? CITIES_LIST.find((c) => c.toLowerCase() === pd.city.trim().toLowerCase()) || pd.city.trim()
    : undefined;
  const pdFacingCap = pd?.facing?.trim()
    ? pd.facing.trim().charAt(0).toUpperCase() + pd.facing.trim().slice(1).toLowerCase()
    : '';
  const pdFacing = ['North', 'South', 'East', 'West'].includes(pdFacingCap) ? pdFacingCap : undefined;

  const [step, setStep] = useState(0);
  const [preset, setPreset] = useState<string>(
    pdWidth || pdLength ? 'custom' : matchedPreset ? matchedPreset.id : '5_marla'
  );
  // kept as typed, so a half-written or wrong number is shown as it is and explained, never silently turned into another
  const [widthText, setWidthText] = useState<string>(String(pdWidth ?? (matchedPreset ? matchedPreset.widthFt : 25)));
  const [lengthText, setLengthText] = useState<string>(String(pdLength ?? (matchedPreset ? matchedPreset.lengthFt : 45)));
  const widthFt = Number(widthText), lengthFt = Number(lengthText);
  const widthError = sideError(widthText, 15, 150);
  const lengthError = sideError(lengthText, 20, 200);
  const [city, setCity] = useState(pdCity || 'Islamabad');
  const [cityQuery, setCityQuery] = useState(pdCity || 'Islamabad');
  const [cityOpen, setCityOpen] = useState(false);
  const [authorityId, setAuthorityId] = useState<string>(authoritiesOf(pdCity || 'Islamabad')[0]?.id || 'GENERAL');
  const [facing, setFacing] = useState(pdFacing || 'North');
  const [cornerPlot, setCornerPlot] = useState(pd ? Boolean(pd.corner) : false);

  const [storeys, setStoreys] = useState<'1' | '2' | '3'>('2');
  const [rooftopMumty, setRooftopMumty] = useState(true);
  const [basement, setBasement] = useState(false);

  const [bedroomsText, setBedroomsText] = useState('3');
  const [bathroomsText, setBathroomsText] = useState('3');
  const [carsText, setCarsText] = useState('1');
  const bedrooms = Number(bedroomsText), bathrooms = Number(bathroomsText), carPorch = Number(carsText);
  const whole = (typed: string, min: number, max: number) => /^\d+$/.test(typed.trim()) && Number(typed) >= min && Number(typed) <= max;
  const roomsError = !whole(bedroomsText, 1, 8) ? 'Bedrooms must be a whole number from 1 to 8.'
    : !whole(bathroomsText, 1, 10) ? 'Bathrooms must be a whole number from 1 to 10.'
    : !whole(carsText, 0, 4) ? 'Cars must be a whole number from 0 to 4.' : null;
  const [drawingRoom, setDrawingRoom] = useState(true);
  const [diningRoom, setDiningRoom] = useState(false);
  const [tvLounge, setTvLounge] = useState(true);
  const [kitchen, setKitchen] = useState(true);
  const [dirtyKitchen, setDirtyKitchen] = useState(false);
  const [prayerRoom, setPrayerRoom] = useState(false);
  const [servantRoom, setServantRoom] = useState(false);

  const [useCustomRoomSizes, setUseCustomRoomSizes] = useState(false);
  const [roomSizes, setRoomSizes] = useState<Record<string, { w: number; l: number }>>(() =>
    Object.fromEntries(D8_ROOM_NORMS.map((r) => [r.key, { w: r.typW, l: r.typL }]))
  );

  const [style, setStyle] = useState('Modern Contemporary');
  const [separateGuest, setSeparateGuest] = useState(true);
  const [crossVentilation, setCrossVentilation] = useState(true);
  const [budgetTier, setBudgetTier] = useState<'economy' | 'standard' | 'luxury'>('standard');
  const [specialNotes, setSpecialNotes] = useState('');

  const filteredCities = useMemo(() => {
    const q = cityQuery.trim().toLowerCase();
    if (!q) return CITIES_LIST;
    return CITIES_LIST.filter((c) => c.toLowerCase().includes(q));
  }, [cityQuery]);

  const matchingAuthorities = useMemo(() => authoritiesOf(city), [city]);

  const authoritySelectOptions = useMemo(() => {
    const opts = (matchingAuthorities.length > 0 ? matchingAuthorities : CITY_OPTIONS).map((a) => ({ value: a.id, label: a.label }));
    return matchingAuthorities.length > 0 ? opts : [{ value: 'GENERAL', label: 'Choose on the next page' }, ...opts];
  }, [matchingAuthorities, city]);

  const selectCity = (picked: string) => {
    setCity(picked);
    setCityQuery(picked);
    setCityOpen(false);
    setAuthorityId(authoritiesOf(picked)[0]?.id || 'GENERAL');
  };

  const handlePresetChange = (id: string) => {
    setPreset(id);
    const found = REFERENCE_PLOT_PRESETS.find((p) => p.id === id);
    if (found) {
      setWidthText(String(found.widthFt));
      setLengthText(String(found.lengthFt));
    }
  };

  const activeNormRooms = useMemo(
    () =>
      D8_ROOM_NORMS.filter((r) => {
        if (r.key === 'drawing') return drawingRoom;
        if (r.key === 'lounge') return tvLounge;
        if (r.key === 'kitchen') return kitchen;
        if (r.key === 'car_porch') return carPorch > 0;
        if (r.key === 'bedroom') return bedrooms > 1;
        return true;
      }),
    [drawingRoom, tvLounge, kitchen, carPorch, bedrooms]
  );

  const buildPromptString = (): string => {
    const presetLabel = REFERENCE_PLOT_PRESETS.find((p) => p.id === preset)?.label || 'custom';
    const storeyLabel = storeys === '1' ? 'single storey' : storeys === '2' ? '2 storey' : '3 storey';
    const authObj = CITIES.find((a) => a.id === authorityId);
    const locationText = `in ${authObj ? authObj.phrase : city}`;

    const sizeClauses: string[] = [];
    if (useCustomRoomSizes) {
      for (const spec of activeNormRooms) {
        const dims = roomSizes[spec.key];
        if (dims && dims.w > 0 && dims.l > 0) {
          sizeClauses.push(`${spec.promptKeyword} ${dims.w}x${dims.l} ft`);
        }
      }
    }

    const parts: string[] = [
      `${presetLabel} house ${widthFt}x${lengthFt}`,
      storeyLabel,
      `${style} style`,
      locationText,
      `${facing} facing`,
      cornerPlot ? 'corner plot' : '',
      basement ? 'with basement' : '',
      `${bedrooms} bedrooms`,
      `${bathrooms} attached bathrooms`,
      drawingRoom ? 'drawing room' : '',
      diningRoom ? 'dining room' : '',
      tvLounge ? 'TV lounge' : '',
      kitchen ? 'kitchen' : '',
      dirtyKitchen ? 'dirty kitchen' : '',
      carPorch > 0 ? `${carPorch}-car porch` : '',
      prayerRoom ? 'prayer room' : '',
      servantRoom ? 'servant room' : '',
      rooftopMumty ? 'rooftop terrace with mumty' : '',
      separateGuest ? 'separate guest entrance' : '',
      crossVentilation ? 'natural cross ventilation' : '',
      ...sizeClauses,
      specialNotes.trim(),
    ].filter(Boolean);
    return parts.join(', ');
  };

  const compiledPreview = buildPromptString();
  const stepBlocked = (step === 0 && Boolean(widthError || lengthError)) || (step === 2 && Boolean(roomsError));

  return (
    <Card padding="lg" className="space-y-6">
      <Stepper steps={STEPS} currentStep={step} />

      {step === 0 && (
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-ink-900">Step 1: Plot Information</h3>
          <div className="grid sm:grid-cols-3 gap-3">
            <Select
              label="Plot Preset"
              value={preset}
              onChange={(e) => handlePresetChange(e.target.value)}
              options={[
                ...REFERENCE_PLOT_PRESETS.map((p) => ({
                  value: p.id,
                  label: `${p.label} (${formatDimensionsFtIn(p.widthFt, p.lengthFt)})`,
                })),
                { value: 'custom', label: 'Custom Dimensions' },
              ]}
            />
            <Input
              label="Plot Width (ft)"
              type="number"
              min={15}
              max={150}
              value={widthText}
              error={widthError}
              onChange={(e) => { setPreset('custom'); setWidthText(e.target.value); }}
            />
            <Input
              label="Plot Length (ft)"
              type="number"
              min={20}
              max={200}
              value={lengthText}
              error={lengthError}
              onChange={(e) => { setPreset('custom'); setLengthText(e.target.value); }}
            />
          </div>
          <div className="grid sm:grid-cols-3 gap-3">
            <div className="relative">
              <label htmlFor="guided-city-input" className="block text-xs font-semibold text-ink-700 mb-1">
                City
              </label>
              <div className="relative">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="guided-city-input"
                  type="text"
                  role="combobox"
                  aria-expanded={cityOpen}
                  aria-autocomplete="list"
                  value={cityQuery}
                  onFocus={() => setCityOpen(true)}
                  onBlur={() => window.setTimeout(() => setCityOpen(false), 150)}
                  onChange={(e) => {
                    const val = e.target.value;
                    setCityQuery(val);
                    setCityOpen(true);
                    if (val.trim()) setCity(val.trim());
                  }}
                  placeholder="Search Pakistani city..."
                  className="w-full rounded-[6px] border border-line bg-surface pl-8 pr-8 py-2 text-xs text-ink-900 focus:outline-none focus:ring-2 focus:ring-accent"
                />
                <ChevronDown className="h-3.5 w-3.5 text-slate-400 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              </div>
              {cityOpen && (
                <ul
                  role="listbox"
                  aria-label="Cities"
                  className="absolute z-20 mt-1 w-full max-h-48 overflow-y-auto rounded-[8px] border border-line bg-white shadow-lg py-1 text-xs"
                >
                  {filteredCities.length > 0 ? (
                    filteredCities.map((c) => (
                      <li key={c}>
                        <button
                          type="button"
                          onMouseDown={(e) => {
                            e.preventDefault();
                            selectCity(c);
                          }}
                          className="w-full px-3 py-1.5 text-left flex items-center justify-between hover:bg-paper cursor-pointer text-ink-900"
                        >
                          <span>{c}</span>
                          {city.toLowerCase() === c.toLowerCase() && <Check className="h-3.5 w-3.5 text-accent" />}
                        </button>
                      </li>
                    ))
                  ) : (
                    <li className="px-3 py-1.5 text-slate-500">Using custom city: &ldquo;{cityQuery}&rdquo;</li>
                  )}
                </ul>
              )}
            </div>

            <Select
              label="Authority / Society"
              value={authorityId}
              onChange={(e) => setAuthorityId(e.target.value)}
              options={authoritySelectOptions}
            />
            <Select
              label="Plot Facing"
              value={facing}
              onChange={(e) => setFacing(e.target.value)}
              options={[
                { value: 'North', label: 'North' },
                { value: 'South', label: 'South' },
                { value: 'East', label: 'East' },
                { value: 'West', label: 'West' },
              ]}
            />
          </div>
          {matchingAuthorities.length === 0 && (
            <p className="flex items-start gap-1.5 text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-[6px] px-3 py-2">
              <Info className="h-3.5 w-3.5 shrink-0 mt-0.5 text-amber-600" />
              <span>We do not have building rules for {city} yet. Pick the authority whose rules you want to follow.</span>
            </p>
          )}
          <label className="inline-flex items-center gap-2 text-xs text-ink-700 cursor-pointer">
            <input type="checkbox" checked={cornerPlot} onChange={(e) => setCornerPlot(e.target.checked)} className="rounded border-line text-accent" />
            <span>Corner plot (dual road frontage)</span>
          </label>
        </div>
      )}

      {step === 1 && (
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-ink-900">Step 2: Building Configuration</h3>
          <Select
            label="Floors / Storeys"
            value={storeys}
            onChange={(e) => setStoreys(e.target.value as '1' | '2' | '3')}
            options={[
              { value: '1', label: 'Ground Floor Only (Single Storey)' },
              { value: '2', label: 'Ground + First Floor (Double Storey)' },
              { value: '3', label: 'Ground + First + Second (Triple Storey)' },
            ]}
          />
          <div className="flex flex-wrap gap-4 text-xs text-ink-700">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={rooftopMumty} onChange={(e) => setRooftopMumty(e.target.checked)} />
              <span>Rooftop terrace &amp; mumty</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={basement} onChange={(e) => setBasement(e.target.checked)} />
              <span>Include basement (subject to society by-laws)</span>
            </label>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-ink-900">Step 3: Room Requirements</h3>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            <Input label="Bedrooms" type="number" min={1} max={8} value={bedroomsText} onChange={(e) => setBedroomsText(e.target.value)} />
            <Input label="Bathrooms" type="number" min={1} max={10} value={bathroomsText} onChange={(e) => setBathroomsText(e.target.value)} />
            <Input label="Car Porch (Cars)" type="number" min={0} max={4} value={carsText} onChange={(e) => setCarsText(e.target.value)} />
          </div>
          {roomsError && <p role="alert" className="text-xs text-danger">{roomsError}</p>}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs text-ink-700 pt-1">
            {[
              ['Drawing Room', drawingRoom, setDrawingRoom],
              ['Dining Room', diningRoom, setDiningRoom],
              ['TV Lounge', tvLounge, setTvLounge],
              ['Main Kitchen', kitchen, setKitchen],
              ['Dirty Kitchen', dirtyKitchen, setDirtyKitchen],
              ['Prayer Room', prayerRoom, setPrayerRoom],
              ['Servant Room', servantRoom, setServantRoom],
            ].map(([label, val, setter]) => (
              <label key={label as string} className="inline-flex items-center gap-2 p-2 rounded-[6px] border border-line bg-paper cursor-pointer">
                <input
                  type="checkbox"
                  checked={val as boolean}
                  onChange={(e) => (setter as React.Dispatch<React.SetStateAction<boolean>>)(e.target.checked)}
                />
                <span>{label as string}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      {step === 3 && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-ink-900">Step 4: Set Room Sizes (Optional)</h3>
              <p className="text-xs text-slate-500">
                Typical sizes from 5 marla plans. Larger plots usually have bigger rooms; adjust as you like.
              </p>
            </div>
            <label className="inline-flex items-center gap-2 text-xs font-semibold text-ink-900 bg-paper border border-line rounded-[6px] px-3 py-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={useCustomRoomSizes}
                onChange={(e) => setUseCustomRoomSizes(e.target.checked)}
              />
              <span>Specify custom room sizes</span>
            </label>
          </div>

          {useCustomRoomSizes ? (
            <div className="grid sm:grid-cols-2 gap-3">
              {activeNormRooms.map((spec) => {
                const cur = roomSizes[spec.key] || { w: spec.typW, l: spec.typL };
                const area = cur.w * cur.l;
                const belowMin = cur.w < spec.minW || cur.l < spec.minL || area < spec.minArea;
                return (
                  <div key={spec.key} className="p-3 rounded-[8px] border border-line bg-paper space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-ink-900">{spec.label}</span>
                      <span className="text-[11px] font-mono text-slate-500">{Math.round(area)} sq ft</span>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        label="Width (ft)"
                        type="number"
                        step="0.5"
                        min={3}
                        max={40}
                        value={cur.w}
                        onChange={(e) =>
                          setRoomSizes((prev) => ({
                            ...prev,
                            [spec.key]: { ...cur, w: Number(e.target.value) || 0 },
                          }))
                        }
                      />
                      <Input
                        label="Length (ft)"
                        type="number"
                        step="0.5"
                        min={3}
                        max={40}
                        value={cur.l}
                        onChange={(e) =>
                          setRoomSizes((prev) => ({
                            ...prev,
                            [spec.key]: { ...cur, l: Number(e.target.value) || 0 },
                          }))
                        }
                      />
                    </div>
                    <p className={`text-[11px] ${belowMin ? 'text-amber-700 font-medium' : 'text-slate-500'}`}>
                      {spec.note}
                      {belowMin ? ' — below recommended minimum' : ''}
                    </p>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="p-4 rounded-[8px] border border-dashed border-line bg-paper/60 text-xs text-slate-600 flex items-center justify-between gap-3">
              <span>Using automatic room sizing from plot proportions and Pakistani residential norms.</span>
              <Button variant="secondary" size="sm" onClick={() => setStep(4)}>
                Skip this step
              </Button>
            </div>
          )}
        </div>
      )}

      {step === 4 && (
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-ink-900">Step 5: Architectural Style</h3>
          <div className="grid sm:grid-cols-3 gap-3">
            {['Modern Contemporary', 'Minimalist', 'Spanish Villa', 'Traditional Pakistani', 'Classical Neo-Colonial'].map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setStyle(s)}
                className={`p-3.5 rounded-[10px] border text-left text-xs font-semibold cursor-pointer ${
                  style === s ? 'border-accent bg-accent-soft/50 text-ink-900' : 'border-line bg-surface text-ink-700 hover:bg-paper'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      )}

      {step === 5 && (
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-ink-900">Step 6: Privacy, Ventilation &amp; Budget</h3>
          <div className="flex flex-wrap gap-4 text-xs text-ink-700">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={separateGuest} onChange={(e) => setSeparateGuest(e.target.checked)} />
              <span>Separate guest entrance to drawing room</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={crossVentilation} onChange={(e) => setCrossVentilation(e.target.checked)} />
              <span>Prioritise natural light &amp; cross-ventilation</span>
            </label>
          </div>
          <Select
            label="Construction Budget Tier"
            value={budgetTier}
            onChange={(e) => setBudgetTier(e.target.value as 'economy' | 'standard' | 'luxury')}
            options={[
              { value: 'economy', label: 'Economy (Standard Grey + C-Grade Finish)' },
              { value: 'standard', label: 'Standard (B-Grade / Balanced)' },
              { value: 'luxury', label: 'Luxury (A+ Imported Finish)' },
            ]}
          />
          <Input
            label="Special Requirements (Optional)"
            placeholder="e.g. Ground-floor elderly bedroom, study room, joint family..."
            value={specialNotes}
            onChange={(e) => setSpecialNotes(e.target.value)}
          />
        </div>
      )}

      {step === 6 && (
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-ink-900">Step 7: Check Your Brief</h3>
          <p className="text-xs text-slate-500">
            This is your brief in words. On the next page you check how we read it, before anything is drawn.
          </p>
          <div className="p-4 rounded-[10px] bg-paper border border-line text-xs font-mono text-ink-900 leading-relaxed">
            {compiledPreview}
          </div>
        </div>
      )}

      <div className="pt-4 border-t border-line flex items-center justify-between">
        <Button
          variant="secondary"
          disabled={step === 0}
          onClick={() => setStep((s) => Math.max(0, s - 1))}
          leftIcon={<ArrowLeft className="h-4 w-4" />}
        >
          Back
        </Button>

        {step < STEPS.length - 1 ? (
          <Button
            variant="primary"
            disabled={stepBlocked}
            onClick={() => setStep((s) => Math.min(STEPS.length - 1, s + 1))}
            rightIcon={<ArrowRight className="h-4 w-4" />}
          >
            Next
          </Button>
        ) : (
          <Button
            variant="accent"
            loading={busy}
            onClick={() => onCompilePrompt(compiledPreview, budgetTier)}
            leftIcon={<Sparkles className="h-4 w-4" />}
          >
            Prepare Design Brief
          </Button>
        )}
      </div>
    </Card>
  );
};
