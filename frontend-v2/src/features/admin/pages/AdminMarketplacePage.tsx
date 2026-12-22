import React, { useState } from 'react';
import { Button, Card, Tabs, Toast } from '../../../design-system';
import { adminApi } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmActionModal } from '../components/ConfirmActionModal';

const AdminMarketplaceContent: React.FC = () => {
  const { values, setValues } = useUrlQueryState({ tab: 'listings', status: '', page: '1' });
  const pageNum = Math.max(1, Number(values.page) || 1);

  const listingsQuery = useAdminQuery(
    () =>
      adminApi.getMarketplaceListings({
        status: values.tab === 'pending' ? 'pending' : values.status,
        page: pageNum,
        page_size: 25,
      }),
    '/api/admin/marketplace/listings',
    [values.tab, values.status, pageNum]
  );
  const categoriesQuery = useAdminQuery(
    () => adminApi.getMarketplaceCategories(),
    '/api/admin/marketplace/categories',
    [values.tab]
  );
  const reviewsQuery = useAdminQuery(
    () => adminApi.getMarketplaceReviews({ reported: 1, page: pageNum, page_size: 25 }),
    '/api/admin/marketplace/reviews',
    [values.tab, pageNum]
  );

  const [modal, setModal] = useState<{ kind: 'listing' | 'review'; id: string | number; decision: string } | null>(null);
  const [decisionMessage, setDecisionMessage] = useState('');
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const listingCols: DataTableColumn<Record<string, any>>[] = [
    { key: 'title', header: 'Listing', render: (l) => <span className="font-semibold text-ink-900">{String(l.title || l.provider_name)}</span> },
    { key: 'category', header: 'Category', render: (l) => <span className="text-xs">{String(l.category || '—')}</span> },
    { key: 'verified', header: 'Owner Verified', render: (l) => <StatusBadge status={l.verified ? 'Verified' : 'Unverified'} /> },
    { key: 'status', header: 'Status', render: (l) => <StatusBadge status={String(l.status || 'Pending')} /> },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (l) => (
        <div className="inline-flex gap-1.5">
          <Button
            variant="primary"
            size="sm"
            disabled={!l.verified}
            title={!l.verified ? 'Only verified professionals can be Live' : undefined}
            onClick={() => {
              setDecisionMessage('');
              setModal({ kind: 'listing', id: l.id, decision: 'approve' });
            }}
          >
            Approve
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              setDecisionMessage('');
              setModal({ kind: 'listing', id: l.id, decision: 'request_changes' });
            }}
          >
            Request Changes
          </Button>
          <Button
            variant="danger"
            size="sm"
            onClick={() => {
              setDecisionMessage('');
              setModal({ kind: 'listing', id: l.id, decision: 'hide' });
            }}
          >
            Hide
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Marketplace Management"
        purpose="Moderate professional listings, categories, featured slots (max 6 per category), and reported reviews."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Marketplace Management' }]}
      />

      <Tabs
        activeId={values.tab}
        onChange={(tab) => setValues({ tab, page: '1' })}
        items={[
          { id: 'listings', label: 'Listings' },
          { id: 'pending', label: 'Pending Listings' },
          { id: 'categories', label: 'Categories' },
          { id: 'reviews', label: 'Reported Reviews' },
        ]}
      />

      {(values.tab === 'listings' || values.tab === 'pending') && (
        <AdminStateGate query={listingsQuery} skeletonRows={4}>
          {(data) => (
            <DataTable
              columns={listingCols}
              rows={data.items}
              rowKey={(l) => String(l.id)}
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              onPageChange={(p) => setValues({ page: String(p) }, false)}
              emptyText="No marketplace listings found."
            />
          )}
        </AdminStateGate>
      )}

      {values.tab === 'categories' && (
        <AdminStateGate query={categoriesQuery} skeletonRows={3}>
          {(data) => (
            <Card padding="lg" className="rounded-[12px] bg-white space-y-2 text-xs">
              {data.items.length === 0 ? (
                <p className="text-[var(--text-2)]">No categories configured.</p>
              ) : (
                data.items.map((c: any) => (
                  <div key={String(c.id)} className="py-2 flex justify-between border-b border-[var(--border)] last:border-0">
                    <span className="font-semibold text-ink-900">{String(c.name)}</span>
                    <span className="font-mono text-[var(--text-2)]">
                      Order: {String(c.ord ?? c.order ?? 0)} · Live: {String(c.live_listings ?? 0)}
                    </span>
                  </div>
                ))
              )}
            </Card>
          )}
        </AdminStateGate>
      )}

      {values.tab === 'reviews' && (
        <AdminStateGate query={reviewsQuery} skeletonRows={4}>
          {(data) => (
            <DataTable
              columns={[
                { key: 'text', header: 'Reported Review', render: (r: any) => <p className="text-xs">{String(r.text || '')}</p> },
                {
                  key: 'actions',
                  header: 'Actions',
                  align: 'right',
                  render: (r: any) => (
                    <Button variant="danger" size="sm" onClick={() => setModal({ kind: 'review', id: r.id, decision: 'hide' })}>
                      Hide Review
                    </Button>
                  ),
                },
              ]}
              rows={data.items}
              rowKey={(r: any) => String(r.id)}
              emptyText="No reported reviews."
            />
          )}
        </AdminStateGate>
      )}

      <ConfirmActionModal
        open={!!modal}
        onClose={() => setModal(null)}
        title={modal ? `${modal.kind === 'review' ? 'Hide review' : `Listing decision: ${modal.decision}`}` : ''}
        description="Provide an audit reason."
        confirmLabel="Confirm"
        destructive={modal?.decision === 'hide' || modal?.decision === 'reject'}
        extraContent={
          modal?.kind === 'listing' ? (
            <textarea
              rows={2}
              value={decisionMessage}
              onChange={(e) => setDecisionMessage(e.target.value)}
              placeholder="Message to listing owner (optional)..."
              className="w-full p-2 rounded-[6px] border border-[var(--border)] text-xs"
            />
          ) : undefined
        }
        onConfirm={async (reason) => {
          if (!modal) return;
          if (modal.kind === 'review') {
            await adminApi.hideMarketplaceReview(modal.id, reason, true);
            await reviewsQuery.refetch();
          } else {
            await adminApi.decideMarketplaceListing({
              id: modal.id,
              decision: modal.decision,
              message: decisionMessage || undefined,
              reason,
            });
            await listingsQuery.refetch();
          }
          setToast({ type: 'success', msg: 'Moderation action recorded.' });
        }}
      />
    </div>
  );
};

export const AdminMarketplacePage: React.FC = () => (
  <RequireScope scope="moderator">
    <AdminMarketplaceContent />
  </RequireScope>
);
