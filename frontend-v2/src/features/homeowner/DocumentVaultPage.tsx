import React, { useCallback, useEffect, useState } from 'react';
import { Download, ExternalLink, FileCode2, FileText, Trash2, Upload } from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton, Toast } from '../../design-system';
import { apiService } from '../../services/apiService';
import { isUpgradeError } from '../../services/upgrade';
import { release2Api, type R2DesignRef, type VaultFile } from '../../services/release2Api';

const formatBytes = (b: number) =>
  b >= 1024 * 1024 ? `${(b / (1024 * 1024)).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`;

export const DocumentVaultPage: React.FC = () => {
  const [designs, setDesigns] = useState<R2DesignRef[]>([]);
  const [files, setFiles] = useState<VaultFile[]>([]);
  const [kinds, setKinds] = useState<string[]>(['plot', 'approval', 'contract', 'receipt', 'drawing', 'photo', 'other']);
  const [usedBytes, setUsedBytes] = useState(0);
  const [maxFileBytes, setMaxFileBytes] = useState(6 * 1024 * 1024);
  const [filterProject, setFilterProject] = useState('');
  const [filterKind, setFilterKind] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [exportingKey, setExportingKey] = useState<string | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const [upTitle, setUpTitle] = useState('');
  const [upKind, setUpKind] = useState('plot');
  const [upProject, setUpProject] = useState('');

  const loadVault = useCallback(async (pid: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await release2Api.getVault(pid || null);
      setFiles(Array.isArray(res.files) ? res.files : []);
      if (Array.isArray(res.kinds) && res.kinds.length > 0) setKinds(res.kinds);
      setUsedBytes(Number(res.used_bytes || 0));
      if (res.max_file_bytes) setMaxFileBytes(Number(res.max_file_bytes));
    } catch (e: any) {
      setError(e?.message || 'Could not load document vault.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    release2Api
      .getDesigns()
      .then((res) => setDesigns(Array.isArray(res.designs) ? res.designs : []))
      .catch(() => setDesigns([]));
  }, []);

  useEffect(() => {
    void loadVault(filterProject);
  }, [filterProject, loadVault]);

  const handleFile = async (f: File) => {
    if (f.size > maxFileBytes) {
      setToast({ type: 'error', msg: `File exceeds ${formatBytes(maxFileBytes)} limit.` });
      return;
    }
    setUploading(true);
    try {
      const dataBase64 = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => {
          const raw = String(reader.result || '');
          const idx = raw.indexOf(',');
          resolve(idx >= 0 ? raw.slice(idx + 1) : raw);
        };
        reader.onerror = () => reject(new Error('Could not read file.'));
        reader.readAsDataURL(f);
      });
      await release2Api.uploadVaultFile({
        project_id: upProject || null,
        title: upTitle.trim() || f.name,
        kind: upKind,
        file_name: f.name,
        data_base64: dataBase64,
      });
      setUpTitle('');
      setToast({ type: 'success', msg: `Uploaded ${f.name}.` });
      await loadVault(filterProject);
    } catch (e: any) {
      setToast({ type: 'error', msg: e?.message || 'Upload failed.' });
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await release2Api.deleteVaultFile(id);
      setToast({ type: 'success', msg: 'File deleted.' });
      await loadVault(filterProject);
    } catch (e: any) {
      setToast({ type: 'error', msg: e?.message || 'Could not delete file.' });
    }
  };

  const handleExport = async (pid: string, fmt: 'pdf' | 'dxf' | 'png') => {
    const key = `${pid}_${fmt}`;
    setExportingKey(key);
    try {
      const { blob, filename } = await apiService.exportFile(fmt, { project_id: pid });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setToast({ type: 'success', msg: `Downloaded ${filename} (${blob.size.toLocaleString()} bytes)` });
    } catch (e: any) {
      if (isUpgradeError(e)) return;
      setToast({ type: 'error', msg: e?.message || `Export failed for ${fmt.toUpperCase()}` });
    } finally {
      setExportingKey(null);
    }
  };

  const visibleFiles = filterKind ? files.filter((f) => f.kind === filterKind) : files;

  return (
    <div className="space-y-6 max-w-[1200px]">
      {toast && (
        <Toast
          tone={toast.type === 'error' ? 'danger' : 'success'}
          title={toast.msg}
          onDismiss={() => setToast(null)}
        />
      )}

      <PageHeader
        title="Document Vault"
        description="Store registry papers, society approvals, receipts, and architect drawings (PDF, PNG, JPG, DXF)."
        actions={
          <Badge tone="neutral">Storage used: {formatBytes(usedBytes)} / 500 MB</Badge>
        }
      />

      <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <input
            value={upTitle}
            onChange={(e) => setUpTitle(e.target.value)}
            placeholder="Document title (optional)"
            className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
          />
          <select
            aria-label="Document kind"
            value={upKind}
            onChange={(e) => setUpKind(e.target.value)}
            className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
          >
            {kinds.map((k) => (
              <option key={k} value={k}>
                {k.charAt(0).toUpperCase() + k.slice(1)}
              </option>
            ))}
          </select>
          <select
            aria-label="Attach to design"
            value={upProject}
            onChange={(e) => setUpProject(e.target.value)}
            className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
          >
            <option value="">General (no design)</option>
            {designs.map((d) => (
              <option key={d.project_id} value={d.project_id}>
                {d.title || d.project_id}
              </option>
            ))}
          </select>
        </div>

        <label
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const f = e.dataTransfer.files?.[0];
            if (f) void handleFile(f);
          }}
          className={`flex flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-4 py-6 text-center cursor-pointer transition-colors ${
            dragging ? 'border-[#C6F35E] bg-[#C6F35E]/10' : 'border-[var(--border)] hover:border-[#C6F35E]/60'
          }`}
        >
          <Upload className="h-5 w-5 text-[#C6F35E]" />
          <span className="text-xs font-medium text-[var(--ink)]">
            {uploading ? 'Uploading...' : 'Drop PDF, PNG, JPG, or DXF here, or click to browse'}
          </span>
          <span className="text-[11px] text-[var(--muted)]">Up to {formatBytes(maxFileBytes)} per file</span>
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.dxf"
            className="hidden"
            disabled={uploading}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void handleFile(f);
              e.target.value = '';
            }}
          />
        </label>
      </Card>

      <div className="flex flex-wrap items-center gap-3">
        <select
          aria-label="Filter by design"
          value={filterProject}
          onChange={(e) => setFilterProject(e.target.value)}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
        >
          <option value="">All designs</option>
          {designs.map((d) => (
            <option key={d.project_id} value={d.project_id}>
              {d.title || d.project_id}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by kind"
          value={filterKind}
          onChange={(e) => setFilterKind(e.target.value)}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
        >
          <option value="">All kinds</option>
          {kinds.map((k) => (
            <option key={k} value={k}>
              {k.charAt(0).toUpperCase() + k.slice(1)}
            </option>
          ))}
        </select>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => void loadVault(filterProject)} />}

      {loading ? (
        <Skeleton className="h-48 w-full rounded-xl" />
      ) : visibleFiles.length === 0 ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<FileText className="h-5 w-5" />}
            title="No documents uploaded yet"
            description="Upload plot registry papers, NOC approvals, contractor receipts, or CAD files above."
          />
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {visibleFiles.map((f) => {
            const isImg = f.mime.startsWith('image/');
            const isDxf = f.file_name.toLowerCase().endsWith('.dxf');
            return (
              <Card key={f.id} padding="md" className="bg-[var(--surface-1)] border-[var(--border)] flex flex-col justify-between gap-3">
                <div className="flex items-start gap-3">
                  {isImg ? (
                    <img
                      src={f.url}
                      alt={f.title}
                      className="h-14 w-14 rounded-lg object-cover border border-[var(--border)] shrink-0"
                    />
                  ) : isDxf ? (
                    <div className="h-14 w-14 rounded-lg bg-[#C6F35E]/15 text-[#C6F35E] grid place-items-center shrink-0">
                      <FileCode2 className="h-6 w-6" />
                    </div>
                  ) : (
                    <div className="h-14 w-14 rounded-lg bg-[var(--surface-2)] text-[var(--ink)] grid place-items-center shrink-0">
                      <FileText className="h-6 w-6" />
                    </div>
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-semibold text-[var(--ink)] truncate">{f.title}</p>
                    <p className="text-[11px] text-[var(--muted)] truncate">{f.file_name}</p>
                    {!f.mine && f.uploaded_by && (
                      <p className="text-[11px] text-[var(--muted)] truncate">From {f.uploaded_by}</p>
                    )}
                    <div className="flex items-center gap-1.5 mt-1">
                      <Badge tone="neutral">{f.kind}</Badge>
                      <span className="text-[11px] text-[var(--muted)]">{formatBytes(f.size)}</span>
                    </div>
                  </div>
                </div>
                <div className="flex items-center justify-between gap-2 border-t border-[var(--border)] pt-2.5">
                  <a
                    href={f.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[#C6F35E] hover:underline"
                  >
                    Open <ExternalLink className="h-3 w-3" />
                  </a>
                  {f.mine && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void handleDelete(f.id)}
                      aria-label={`Delete ${f.title}`}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-red-400" />
                    </Button>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-3">
        <h2 className="text-sm font-bold text-[var(--ink)]">Drawings from my designs</h2>
        {designs.length === 0 ? (
          <p className="text-xs text-[var(--muted)]">No saved designs yet.</p>
        ) : (
          <div className="divide-y divide-[var(--border)]">
            {designs.map((d) => {
              const plotObj = d.plot as any;
              const plotText =
                typeof plotObj === 'string'
                  ? plotObj
                  : plotObj && typeof plotObj === 'object'
                  ? String(plotObj.label || plotObj.size || (plotObj.width_ft && plotObj.depth_ft ? `${plotObj.width_ft}×${plotObj.depth_ft} ft` : '') || '')
                  : '';
              const metaText = [plotText, (d as any).style, d.authority].filter(Boolean).join(' · ') || d.project_id;
              return (
              <div key={d.project_id} className="py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div>
                  <p className="font-semibold text-[var(--ink)]">{d.title || d.project_id}</p>
                  <p className="text-[var(--muted)]">{metaText}</p>
                </div>
                <div className="flex items-center gap-2">
                  {(['pdf', 'dxf', 'png'] as const).map((fmt) => (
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
                      onClick={() => void handleExport(d.project_id, fmt)}
                    >
                      {fmt.toUpperCase()}
                    </Button>
                  ))}
                </div>
              </div>
              );
            })}
          </div>
        )}
      </Card>
    </div>
  );
};
