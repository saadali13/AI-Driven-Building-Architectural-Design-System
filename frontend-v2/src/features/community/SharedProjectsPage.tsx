import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Share2, ExternalLink, BadgeCheck, Trash2, RefreshCw } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton, Tabs } from '../../design-system';
import { apiService } from '../../services/apiService';
import { communityApi } from '../../services/communityApi';
import { useAuth } from '../../auth/useAuth';
import { sqFtToMarla } from '../../domain/units';
import { getProjectId, getProjectTitle } from '../homeowner/projectHelpers';

interface SharedProjectsPageProps {
  assignedOnly?: boolean;
}

export const SharedProjectsPage: React.FC<SharedProjectsPageProps> = ({
  assignedOnly = false,
}) => {
  const { user } = useAuth();
  const [tab, setTab] = useState<'with-me' | 'by-me'>('with-me');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [withMe, setWithMe] = useState<any[]>([]);
  const [openByProject, setOpenByProject] = useState<Record<string, number>>({});
  const [byMeGroups, setByMeGroups] = useState<Array<{ project: any; shares: any[] }>>([]);
  const [revokingId, setRevokingId] = useState<string | number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [items, sumRes] = await Promise.all([
        apiService.getSharesWithMe(),
        communityApi.getReviewsSummary().catch(() => null),
      ]);
      const sorted = [...items].sort((a, b) => {
        const pidA = String(a.project_id || a.id);
        const pidB = String(b.project_id || b.id);
        const openA = map[pidA] ?? 0;
        const openB = map[pidB] ?? 0;
        const awaitA = openA > 0 || !(pidA in map) ? 1 : 0;
        const awaitB = openB > 0 || !(pidB in map) ? 1 : 0;
        if (awaitB !== awaitA) return awaitB - awaitA;
        return Number(b.created_at || 0) - Number(a.created_at || 0);
      });
      setWithMe(sorted);
      const map: Record<string, number> = {};
      if (Array.isArray(sumRes?.reviewing)) {
        for (const r of sumRes.reviewing) {
          map[String(r.project_id)] = Number(r.open || 0);
        }
      }
      setOpenByProject(map);
      if (!assignedOnly) {
        const projects = await apiService.getProjects();
        const list = Array.isArray(projects) ? projects : [];
        const groups = await Promise.all(
          list.map(async (p) => {
            const pid = getProjectId(p);
            const shares = pid ? await apiService.getProjectShares(pid).catch(() => []) : [];
            return { project: p, shares };
          })
        );
        setByMeGroups(groups.filter((g) => g.shares.length > 0));
      }
    } catch (e: any) {
      setError(e?.message || 'Could not load shared projects.');
    } finally {
      setLoading(false);
    }
  }, [assignedOnly]);

  useEffect(() => {
    const t = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(t);
  }, [load]);

  const handleRevoke = async (shareId: number | string) => {
    setRevokingId(shareId);
    try {
      await apiService.revokeShare(shareId);
      await load();
    } catch (e: any) {
      setError(e?.message || 'Could not revoke access.');
    } finally {
      setRevokingId(null);
    }
  };

  return (
    <div className="space-y-6 animate-fade-rise">
      <PageHeader
        title={assignedOnly ? 'Client Designs' : 'Shared Projects'}
        description={
          assignedOnly
            ? 'Designs homeowners sent you for review. Homeowners choose you in the Marketplace and send a design; you see it read-only and can pin comments on the plan.'
            : 'Designs shared with you by others, and projects you have shared.'
        }
      />

      {!assignedOnly && (
        <Tabs
          activeId={tab}
          onChange={(id) => setTab(id as 'with-me' | 'by-me')}
          items={[
            { id: 'with-me', label: `Shared with me (${withMe.length})` },
            {
              id: 'by-me',
              label: `Shared by me (${byMeGroups.reduce((a, g) => a + g.shares.length, 0)})`,
            },
          ]}
        />
      )}

      {loading && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <Card key={i} padding="md" className="space-y-3">
              <Skeleton className="aspect-[4/3] w-full" />
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="h-3 w-1/2" />
            </Card>
          ))}
        </div>
      )}

      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-50/40 space-y-3">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={load} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}

      {!loading && !error && (assignedOnly || tab === 'with-me') && (
        withMe.length === 0 ? (
          <Card padding="lg">
            <EmptyState
              icon={<Share2 className="h-5 w-5" />}
              title={assignedOnly ? 'No client designs yet' : 'Nothing shared with you yet'}
              description={
                assignedOnly
                  ? 'Homeowners send you designs from your Marketplace listing. Get verified and publish a listing so they can find you.'
                  : 'When a homeowner shares a design with your email address, it will appear here for read-only viewing.'
              }
              action={
                assignedOnly ? (
                  <Link to={user?.role === 'contractor' ? '/app/contractor/listings' : '/app/architect/listings'}>
                    <Button variant="primary" size="sm">Create your listing</Button>
                  </Link>
                ) : undefined
              }
            />
          </Card>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {withMe.map((item) => {
              const pid = item.project_id || item.id;
              const proj = item.project || {};
              const thumb =
                item.thumbnail_url ||
                item.plan_url ||
                item.image_url ||
                proj.plan_image ||
                proj.images?.ground_furnishing ||
                proj.images?.ground ||
                proj.thumbnail;
              const w = proj.plot?.width_ft;
              const l = proj.plot?.length_ft;
              const marla = proj.plot?.marla || (w && l ? `${sqFtToMarla(w * l).toFixed(1)} Marla` : '');
              const storeys = proj.storeys || proj.floors;
              const openCount = openByProject[String(pid)] || 0;
              return (
                <Card key={item.share_id || item.id || pid} padding="none" className="overflow-hidden bg-white flex flex-col justify-between">
                  <div>
                    <div className="aspect-[4/3] bg-[#FAF8F5] border-b border-line flex items-center justify-center overflow-hidden">
                      {thumb ? (
                        <img src={thumb} alt={proj.title || item.title || 'Shared design'} className="w-full h-full object-contain bg-white p-2" />
                      ) : (
                        <Share2 className="h-8 w-8 text-slate-300" />
                      )}
                    </div>
                    <div className="p-4 space-y-1.5">
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="text-sm font-bold text-ink-900 line-clamp-1">
                          {proj.title || item.title || item.project_title || pid}
                        </h3>
                        <div className="flex items-center gap-1 shrink-0">
                          {openCount > 0 && <Badge tone="warning">{openCount} open</Badge>}
                          <Badge tone="neutral">View only</Badge>
                        </div>
                      </div>
                      {(w && l) || storeys ? (
                        <p className="text-xs font-mono text-[var(--text-2)] tabular-nums">
                          {w && l ? `${w}' × ${l}'${marla ? ` (${marla})` : ''}` : ''}
                          {w && l && storeys ? ' · ' : ''}
                          {storeys ? `${storeys} storey${Number(storeys) > 1 ? 's' : ''}` : ''}
                        </p>
                      ) : null}
                      <p className="text-xs text-slate-500 flex items-center gap-1">
                        <span>By {item.owner_name || item.owner_email || 'Owner'}</span>
                        {item.owner_verified && <BadgeCheck className="h-3.5 w-3.5 text-accent" />}
                      </p>
                      {item.created_at && (
                        <p className="text-[11px] font-mono text-slate-400">
                          Shared {new Date(Number(item.created_at) * 1000).toLocaleDateString()}
                        </p>
                      )}
                      {(item.message || item.note) && (
                        <p className="text-xs text-ink-700 bg-[#FAF8F5] border border-line rounded p-2 mt-1">
                          &ldquo;{item.message || item.note}&rdquo;
                        </p>
                      )}
                    </div>
                  </div>
                  <div className="px-4 py-2.5 bg-[#FAF8F5] border-t border-line flex justify-end">
                    <Link to={`/app/homeowner/workspace/${encodeURIComponent(pid)}?tab=2d`}>
                      <Button variant="primary" size="sm" rightIcon={<ExternalLink className="h-3.5 w-3.5" />}>
                        Open Read-Only
                      </Button>
                    </Link>
                  </div>
                </Card>
              );
            })}
          </div>
        )
      )}

      {!loading && !error && !assignedOnly && tab === 'by-me' && (
        byMeGroups.length === 0 ? (
          <Card padding="lg">
            <EmptyState
              icon={<Share2 className="h-5 w-5" />}
              title="You haven't shared any projects yet"
              description="Open any of your saved projects and click Share to send a read-only link by email."
              action={
                <Link to="/app/homeowner/projects">
                  <Button variant="primary" size="sm">Go to My Projects</Button>
                </Link>
              }
            />
          </Card>
        ) : (
          <div className="space-y-4">
            {byMeGroups.map(({ project, shares }) => {
              const pid = getProjectId(project);
              return (
                <Card key={pid} padding="md" className="space-y-3 bg-white">
                  <div className="flex items-center justify-between border-b border-line pb-2">
                    <h3 className="text-sm font-bold text-ink-900">{getProjectTitle(project)}</h3>
                    <Link to={`/app/homeowner/workspace/${encodeURIComponent(pid)}`} className="text-xs text-accent hover:underline">
                      Open project
                    </Link>
                  </div>
                  <div className="divide-y divide-line">
                    {shares.map((s: any) => (
                      <div key={s.id || s.share_id} className="py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div>
                          <p className="font-semibold text-ink-900">
                            {s.recipient_name || s.email || s.recipient_email || 'Recipient'}
                          </p>
                          {s.message && <p className="text-[11px] text-slate-500">&ldquo;{s.message}&rdquo;</p>}
                        </div>
                        <Button
                          variant="ghost"
                          size="sm"
                          loading={revokingId === (s.id || s.share_id)}
                          onClick={() => handleRevoke(s.id || s.share_id)}
                          className="text-danger hover:bg-red-50"
                          leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                        >
                          Revoke
                        </Button>
                      </div>
                    ))}
                  </div>
                </Card>
              );
            })}
          </div>
        )
      )}
    </div>
  );
};
