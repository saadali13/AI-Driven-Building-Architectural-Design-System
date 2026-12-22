import React, { useRef, useState } from 'react';
import { Upload, FileImage, AlertTriangle, CheckCircle2, X, Loader2 } from 'lucide-react';
import { Badge, Button, Card } from '../../design-system';
import { apiService } from '../../services/apiService';

export interface PlotImageDetails {
  width_ft: string;
  length_ft: string;
  facing: string;
  corner: boolean;
  society: string;
  city: string;
  area_text: string;
  confidence?: 'high' | 'medium' | 'low';
  warnings?: string[];
  evidence?: Array<{ field: string; text: string }>;
  notes?: string;
}

interface PlotImageCardProps {
  methodLabel: string;
  onAddToBrief: (details: PlotImageDetails, briefSentence: string) => void;
}

const ALLOWED_MIMES = new Set(['image/jpeg', 'image/png', 'image/webp', 'application/pdf']);
const MAX_BYTES = 6 * 1024 * 1024;

function buildPlotBriefSentence(d: PlotImageDetails): string {
  const parts: string[] = [];
  const w = Number(d.width_ft);
  const l = Number(d.length_ft);
  if (Number.isFinite(w) && w > 0 && Number.isFinite(l) && l > 0) {
    parts.push(`Plot ${w}x${l} ft`);
  }
  if (d.area_text.trim()) parts.push(d.area_text.trim());
  const loc = [d.society.trim(), d.city.trim()].filter(Boolean).join(' ');
  if (loc) parts.push(loc);
  if (d.facing.trim()) parts.push(`${d.facing.trim().toLowerCase()} facing`);
  if (d.corner) parts.push('corner plot');
  return parts.length > 0 ? `${parts.join(', ')} (from my plot image).` : '';
}

export const PlotImageCard: React.FC<PlotImageCardProps> = ({ methodLabel, onAddToBrief }) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [fileName, setFileName] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [reading, setReading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [details, setDetails] = useState<PlotImageDetails | null>(null);
  const [applied, setApplied] = useState(false);

  const clearImage = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFileName(null);
    setPreviewUrl(null);
    setDetails(null);
    setError(null);
    setApplied(false);
    if (inputRef.current) inputRef.current.value = '';
  };

  const processFile = async (file: File) => {
    setError(null);
    setDetails(null);
    setApplied(false);

    if (!ALLOWED_MIMES.has(file.type)) {
      setError('Upload a JPG, PNG, WEBP image or a PDF.');
      return;
    }
    if (file.size > MAX_BYTES) {
      setError('The file must be under 6 MB.');
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFileName(file.name);
    if (file.type.startsWith('image/')) {
      setPreviewUrl(URL.createObjectURL(file));
    } else {
      setPreviewUrl(null);
    }

    setReading(true);
    try {
      const dataBase64 = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => {
          const result = String(reader.result || '');
          const idx = result.indexOf(',');
          resolve(idx >= 0 ? result.slice(idx + 1) : result);
        };
        reader.onerror = () => reject(new Error('Could not read the selected file.'));
        reader.readAsDataURL(file);
      });

      const res = await apiService.readPlotImage({
        mime: file.type,
        data_base64: dataBase64,
      });

      setDetails({
        width_ft: res.width_ft != null ? String(res.width_ft) : '',
        length_ft: res.length_ft != null ? String(res.length_ft) : '',
        facing: res.facing ? String(res.facing) : '',
        corner: res.corner === true,
        society: res.society ? String(res.society) : '',
        city: res.city ? String(res.city) : '',
        area_text: res.area_text ? String(res.area_text) : '',
        confidence: res.confidence || 'low',
        warnings: Array.isArray(res.warnings) ? res.warnings : [],
        evidence: Array.isArray(res.evidence) ? res.evidence : [],
        notes: res.notes ? String(res.notes) : '',
      });
    } catch (err: any) {
      setError(
        err?.message ||
          'The image could not be read. Try a clearer photo, or type the plot size instead.'
      );
    } finally {
      setReading(false);
    }
  };

  const evidenceFor = (field: string): string | undefined =>
    details?.evidence?.find((e) => e.field === field)?.text;

  const confTone =
    details?.confidence === 'high'
      ? 'success'
      : details?.confidence === 'medium'
      ? 'warning'
      : 'neutral';

  return (
    <Card padding="md" className="space-y-3 bg-surface border-line">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileImage className="h-4 w-4 text-accent" />
          <h3 className="text-xs font-bold text-ink-900">
            Add a plot image <span className="font-normal text-slate-500">(optional)</span>
          </h3>
        </div>
        {fileName && (
          <button
            type="button"
            onClick={clearImage}
            className="text-[11px] text-slate-500 hover:text-danger inline-flex items-center gap-1 cursor-pointer"
          >
            <X className="h-3 w-3" /> Remove
          </button>
        )}
      </div>

      <p className="text-[11px] text-slate-500">
        We read the plot size, facing and society from your image; the design is generated from those details.
      </p>

      <input
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp,application/pdf"
        className="sr-only"
        id="plot-image-file-input"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) processFile(file);
        }}
      />

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const file = e.dataTransfer.files?.[0];
          if (file) processFile(file);
        }}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        className={`rounded-[8px] border border-dashed p-3.5 text-center transition-colors cursor-pointer ${
          dragging
            ? 'border-accent bg-accent-soft/40'
            : 'border-line bg-[#FAF8F5] hover:border-accent/60'
        }`}
      >
        <div className="flex flex-col sm:flex-row items-center justify-center gap-2 text-xs text-ink-700">
          {reading ? (
            <>
              <Loader2 className="h-4 w-4 text-accent animate-spin" />
              <span>Reading plot details from {fileName}...</span>
            </>
          ) : (
            <>
              <Upload className="h-4 w-4 text-accent shrink-0" />
              <span>
                {fileName
                  ? `Selected: ${fileName} (click or drop to replace)`
                  : 'Drop an allotment letter, site plan, sketch or plot photo — or click to browse'}
              </span>
            </>
          )}
        </div>
        <p className="text-[10px] text-slate-500 mt-1">
          JPG, PNG, WEBP or PDF · max 6 MB · kept only in your browser
        </p>
      </div>

      {previewUrl && (
        <div className="flex items-center gap-3 p-2 rounded-[6px] bg-[#FAF8F5] border border-line">
          <img
            src={previewUrl}
            alt="Uploaded plot preview"
            className="h-14 w-20 object-cover rounded border border-line bg-white shrink-0"
          />
          <div className="text-[11px] text-slate-500 truncate">
            <p className="font-medium text-ink-900 truncate">{fileName}</p>
            <p>Preview stays local in your browser.</p>
          </div>
        </div>
      )}

      {error && (
        <div role="alert" className="p-3 rounded-[6px] bg-red-50 border border-red-200 text-xs text-danger">
          {error}
        </div>
      )}

      {details && (
        <div className="p-3.5 rounded-[8px] border border-line bg-[#FAF8F5] space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-ink-900">Read Plot Details (Editable)</span>
            <Badge tone={confTone}>Confidence: {details.confidence}</Badge>
          </div>

          {details.warnings && details.warnings.length > 0 && (
            <div className="p-2.5 rounded-[6px] bg-amber-50 border border-amber-200 text-[11px] text-warning space-y-1">
              {details.warnings.map((w, i) => (
                <p key={i} className="flex items-start gap-1.5">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                  <span>{w}</span>
                </p>
              ))}
            </div>
          )}

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
            <PlotField
              label="Width (ft)"
              value={details.width_ft}
              evidence={evidenceFor('width_ft')}
              onChange={(v) => setDetails({ ...details, width_ft: v })}
            />
            <PlotField
              label="Length (ft)"
              value={details.length_ft}
              evidence={evidenceFor('length_ft')}
              onChange={(v) => setDetails({ ...details, length_ft: v })}
            />
            <PlotField
              label="Area"
              value={details.area_text}
              evidence={evidenceFor('area_text')}
              placeholder="e.g. 10 Marla"
              onChange={(v) => setDetails({ ...details, area_text: v })}
            />
            <div>
              <label className="block text-[11px] font-semibold text-ink-700 mb-1">Facing</label>
              <select
                value={details.facing}
                onChange={(e) => setDetails({ ...details, facing: e.target.value })}
                className="w-full rounded-[6px] border border-line bg-white px-2.5 py-1.5 text-xs text-ink-900"
              >
                <option value="">Not specified</option>
                <option value="north">North</option>
                <option value="south">South</option>
                <option value="east">East</option>
                <option value="west">West</option>
              </select>
              {evidenceFor('facing') && (
                <span className="block text-[10px] text-slate-500 mt-0.5">
                  From: &ldquo;{evidenceFor('facing')}&rdquo;
                </span>
              )}
            </div>
            <PlotField
              label="Society / Sector"
              value={details.society}
              evidence={evidenceFor('society')}
              placeholder="e.g. DHA Phase 6"
              onChange={(v) => setDetails({ ...details, society: v })}
            />
            <PlotField
              label="City"
              value={details.city}
              evidence={evidenceFor('city')}
              placeholder="e.g. Lahore"
              onChange={(v) => setDetails({ ...details, city: v })}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <label className="inline-flex items-center gap-2 text-xs text-ink-700 cursor-pointer">
              <input
                type="checkbox"
                checked={details.corner}
                onChange={(e) => setDetails({ ...details, corner: e.target.checked })}
                className="rounded border-line text-accent"
              />
              <span>Corner plot</span>
              {evidenceFor('corner') && (
                <span className="text-[10px] text-slate-500">
                  (from &ldquo;{evidenceFor('corner')}&rdquo;)
                </span>
              )}
            </label>

            <div className="flex items-center gap-2">
              {applied && (
                <span className="text-[11px] text-success inline-flex items-center gap-1">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Added to {methodLabel}
                </span>
              )}
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  const sentence = buildPlotBriefSentence(details);
                  onAddToBrief(details, sentence);
                  setApplied(true);
                }}
              >
                Add to my brief
              </Button>
            </div>
          </div>
        </div>
      )}
    </Card>
  );
};

const PlotField: React.FC<{
  label: string;
  value: string;
  evidence?: string;
  placeholder?: string;
  onChange: (value: string) => void;
}> = ({ label, value, evidence, placeholder, onChange }) => (
  <div>
    <label className="block text-[11px] font-semibold text-ink-700 mb-1">{label}</label>
    <input
      type="text"
      value={value}
      placeholder={placeholder}
      onChange={(e) => onChange(e.target.value)}
      className="w-full rounded-[6px] border border-line bg-white px-2.5 py-1.5 text-xs text-ink-900"
    />
    {evidence && (
      <span className="block text-[10px] text-slate-500 mt-0.5 truncate" title={evidence}>
        From: &ldquo;{evidence}&rdquo;
      </span>
    )}
  </div>
);
