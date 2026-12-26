import React, { useCallback, useEffect, useState } from 'react';
import { Download, ExternalLink, FileCode2, FileText, FolderOpen, Trash2, Upload, X } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton } from '../../design-system';
import { apiService } from '../../services/apiService';
import { isUpgradeError } from '../../services/upgrade';
import { R2DesignRef, release2Api, VaultFile } from '../../services/release2Api';

type ExportFmt = 'pdf' | 'dxf' | 'svg' | 'png' | 'obj';

const EXPORT_BUTTONS: Array<{ fmt: ExportFmt; label: string }> = [
  { fmt: 'pdf', label: 'PDF set' },
  { fmt: 'dxf', label: 'DXF' },
  { fmt: 'svg', label: 'SVG' },
  { fmt: 'png', label: 'PNG' },
  { fmt: 'obj', label: 'OBJ' },
];

function formatPlot(plot: any): string {
  if (!plot) return '';
  if (typeof plot === 'string') return plot;
  if (typeof plot === 'object') {
    return String(
      plot.label ||
        plot.size ||
        (plot.width_ft && plot.depth_ft ? `${plot.width_ft}×${plot.depth_ft} ft` : '') ||
        ''
    );
  }
  return '';
}

function formatBytes(bytes: number): string {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function readBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Could not read file.'));
    reader.onload = () => {
      const res = String(reader.result || '');
      const idx = res.indexOf('base64,');
      resolve(idx >= 0 ? res.slice(idx + 7) : res);
    };
    reader.readAsDataURL(file);
  });
}

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const ArchitectDocumentsPage: React.FC = () => {
  const [designs, setDesigns] = useState<R2DesignRef[]>([]);
  const [vaultByDesign, setVaultByDesign] = useState<Record<string, VaultFile[]>>({});
  const [kinds, setKinds] = useState<string[]>(['drawing', 'plot', 'approval', 'contract', 'receipt', 'photo', 'other']);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exportingKey, setExportingKey] = useState<string | null>(null);
  const [uploadingFor, setUploadingFor] = useState<string | null>(null);
  const [kindByDesign, setKindByDesign] = useState<Record<string, string>>({});
  const [titleByDesign, setTitleByDesign] = useState<Record<string, string>>({});
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const loadDesignVault = useCallback(async (projectId: string) => {
    const res = await release2Api.getVault(projectId);
    if (Array.isArray(res?.kinds) && res.kinds.length > 0) setKinds(res.kinds);
    setVaultByDesign((prev) => ({
      ...prev,
      [projectId]: Array.isArray(res?.files) ? res.files : [],
    }));
  }, []);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await release2Api.getDesigns();
      const list = Array.isArray(res?.designs) ? res.designs : [];
      setDesigns(list);
      const entries = await Promise.all(
        list.map(async (d) => {
          try {
            const v = await release2Api.getVault(d.project_id);
            if (Array.isArray(v?.kinds) && v.kinds.length > 0) setKinds(v.kinds);
            return [d.project_id, Array.isArray(v?.files) ? v.files : []] as const;
          } catch {
            return [d.project_id, [] as VaultFile[]] as const;
          }
        })
      );
      setVaultByDesign(Object.fromEntries(entries));
    } catch (e: any) {
      setError(e?.message || 'Could not load technical documents.');
      setDesigns([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleExport = async (d: R2DesignRef, fmt: ExportFmt) => {
    const key = `${d.project_id}_${fmt}`;
    setExportingKey(key);
    setToast(null);
    try {
      const { blob, filename } = await apiService.exportFile(fmt, { project_id: d.design_id || d.project_id });
      triggerDownload(blob, filename || `${d.project_id}.${fmt}`);
      setToast({ type: 'success', msg: `Exported ${filename || fmt.toUpperCase()}.` });
    } catch (e: any) {
      if (isUpgradeError(e)) return;
      setToast({ type: 'error', msg: e?.message || `Could not export ${fmt.toUpperCase()}.` });
    } finally {
      setExportingKey(null);
    }
  };

  const handleUpload = async (projectId: string, designTitle: string, file: File | null) => {
    if (!file) return;
    setUploadingFor(projectId);
    setToast(null);
    try {
      const data_base64 = await readBase64(file);
      const kind = kindByDesign[projectId] || 'drawing';
      const title = (titleByDesign[projectId] || '').trim() || file.name;
      await release2Api.uploadVaultFile({
        project_id: projectId,
        title,
        kind,
        file_name: file.name,
        data_base64,
      });
      setTitleByDesign((p) => ({ ...p, [projectId]: '' }));
      setToast({ type: 'success', msg: `Uploaded ${file.name} to ${designTitle}.` });
      await loadDesignVault(projectId);
    } catch (e: any) {
      setToast({ type: 'error', msg: e?.message || 'Upload failed.' });
    } finally {
      setUploadingFor(null);
    }
  };

  const handleDelete = async (projectId: string, fileId: number) => {
    setToast(null);
    try {
      await release2Api.deleteVaultFile(fileId);
      setToast({ type: 'success', msg: 'File removed.' });
      await loadDesignVault(projectId);
    } catch (e: any) {
      setToast({ type: 'error', msg: e?.message || 'Could not delete file.' });
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Technical Documents"
        description="Export CAD/3D drawing sets and upload sheets directly to each client's document vault."
      />

      {toast && (
        <div
          role="status"
          className={`rounded-[10px] border px-4 py-2.5 text-xs flex items-center justify-between ${
            toast.type === 'success'
              ? 'border-[#C2E76B]/40 bg-[#C2E76B]/10 text-[var(--ink)]'
              : 'border-red-500/40 bg-red-500/10 text-red-300'
          }`}
        >
          <span>{toast.msg}</span>
          <button type="button" onClick={() => setToast(null)} className="text-[var(--muted)] hover:text-[var(--ink)]">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-[10px] border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-300 flex items-center justify-between">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={() => void loadAll()}>
            Retry
          </Button>
        </div>
      )}

      {loading ? (
        <Skeleton className="h-56 w-full rounded-[12px]" />
      ) : designs.length === 0 ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<FolderOpen className="h-5 w-5" />}
            title="No technical documents yet"
            description="Owned and client-shared designs will appear here with CAD/PDF exports and shared vault files."
          />
        </Card>
      ) : (
        <div className="space-y-4">
          {designs.map((d) => {
            const files = vaultByDesign[d.project_id] || [];
            const selectedKind = kindByDesign[d.project_id] || 'drawing';
            const plotStr = formatPlot(d.plot);
            const meta = [plotStr, (d as any).style, d.authority].filter(Boolean).join(' · ') || d.project_id;
            return (
              <Card key={d.project_id} padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border)] pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-sm font-bold text-[var(--ink)]">{d.title || d.project_id}</h2>
                      {d.relation === 'shared' && (
                        <Badge tone="neutral">
                          Shared{(d as any).owner_name ? ` · ${(d as any).owner_name}` : ''}
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs text-[var(--muted)] mt-0.5">{meta}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {EXPORT_BUTTONS.map(({ fmt, label }) => (
                      <Button
                        key={fmt}
                        variant="secondary"
                        size="sm"
                        disabled={d.has_drawings === false}
                        title={
                          d.has_drawings === false
                            ? 'Drawings for this design are not on this server'
                            : undefined
                        }
                        loading={exportingKey === `${d.project_id}_${fmt}`}
                        leftIcon={<Download className="h-3 w-3" />}
                        onClick={() => void handleExport(d, fmt)}
                      >
                        {label}
                      </Button>
                    ))}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <input
                    type="text"
                    placeholder="Drawing title (optional)"
                    value={titleByDesign[d.project_id] || ''}
                    onChange={(e) => setTitleByDesign((p) => ({ ...p, [d.project_id]: e.target.value }))}
                    className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)] min-w-[200px] flex-1"
                  />
                  <select
                    aria-label="Document kind"
                    value={selectedKind}
                    onChange={(e) => setKindByDesign((p) => ({ ...p, [d.project_id]: e.target.value }))}
                    className="h-9 px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
                  >
                    {kinds.map((k) => (
                      <option key={k} value={k}>
                        {k}
                      </option>
                    ))}
                  </select>
                  <label className="inline-flex items-center gap-1.5 h-9 px-3 rounded-[8px] bg-[#C2E76B] text-[#11150C] text-xs font-semibold cursor-pointer hover:brightness-95">
                    <Upload className="h-3.5 w-3.5" />
                    <span>{uploadingFor === d.project_id ? 'Uploading…' : 'Upload to Vault'}</span>
                    <input
                      type="file"
                      accept=".pdf,.png,.jpg,.jpeg,.dxf"
                      disabled={uploadingFor === d.project_id}
                      onChange={(e) => {
                        const f = e.target.files?.[0] || null;
                        e.target.value = '';
                        void handleUpload(d.project_id, d.title || 'this design', f);
                      }}
                      className="sr-only"
                    />
                  </label>
                </div>

                {files.length === 0 ? (
                  <p className="text-xs text-[var(--muted)]">No vault files attached to this design yet.</p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                    {files.map((f) => {
                      const isImg = f.mime?.startsWith('image/');
                      const isDxf = f.file_name?.toLowerCase().endsWith('.dxf');
                      return (
                        <div
                          key={f.id}
                          className="rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] p-3 flex items-center justify-between gap-3"
                        >
                          <div className="flex items-center gap-2.5 min-w-0">
                            {isImg ? (
                              <img
                                src={f.url}
                                alt={f.title}
                                className="h-10 w-10 rounded object-cover border border-[var(--border)] shrink-0"
                              />
                            ) : isDxf ? (
                              <div className="h-10 w-10 rounded bg-[#C2E76B]/15 text-[#C2E76B] grid place-items-center shrink-0">
                                <FileCode2 className="h-5 w-5" />
                              </div>
                            ) : (
                              <div className="h-10 w-10 rounded bg-[var(--surface-1)] text-[var(--ink)] grid place-items-center shrink-0">
                                <FileText className="h-5 w-5" />
                              </div>
                            )}
                            <div className="min-w-0">
                              <p className="text-xs font-semibold text-[var(--ink)] truncate">{f.title}</p>
                              <p className="text-[11px] text-[var(--muted)] truncate">
                                {f.kind} · {formatBytes(f.size)}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <a
                              href={f.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-xs font-semibold text-[#C2E76B] hover:underline"
                            >
                              Open <ExternalLink className="h-3 w-3" />
                            </a>
                            {f.mine && (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => void handleDelete(d.project_id, f.id)}
                                aria-label={`Delete ${f.title}`}
                              >
                                <Trash2 className="h-3.5 w-3.5 text-red-400" />
                              </Button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};
