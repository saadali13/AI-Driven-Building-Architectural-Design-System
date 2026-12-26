import React, { useCallback, useEffect, useState } from 'react';
import { Pencil, Plus, Trash2, Users, Wrench, X } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton } from '../../design-system';
import { proWorkApi } from '../../services/proWorkApi';
import { release2Api } from '../../services/release2Api';
import { formatLabel } from '../../utils/labels';

interface TeamMember {
  id: number;
  name: string;
  trade: string;
  phone: string;
  daily_rate_pkr: number;
  contract_id?: number | null;
  active: number | boolean;
}

interface EquipmentItem {
  id: number;
  name: string;
  kind: string;
  owned: number | boolean;
  status: 'available' | 'on_site' | 'maintenance';
  contract_id?: number | null;
  notes?: string;
}

function formatPkr(amount: number): string {
  return `Rs ${Math.round(Number(amount) || 0).toLocaleString('en-PK')}`;
}

export const ContractorTeamPage: React.FC = () => {
  const [tab, setTab] = useState<'team' | 'equipment'>('team');
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [trades, setTrades] = useState<string[]>([
    'mason',
    'steel_fixer',
    'carpenter',
    'electrician',
    'plumber',
    'painter',
    'tile_fixer',
    'labour',
    'supervisor',
    'other',
  ]);
  const [teamSummary, setTeamSummary] = useState<{ active: number; daily_cost_pkr: number; on_contracts: number }>({
    active: 0,
    daily_cost_pkr: 0,
    on_contracts: 0,
  });

  const [equipment, setEquipment] = useState<EquipmentItem[]>([]);
  const [statuses, setStatuses] = useState<string[]>(['available', 'on_site', 'maintenance']);
  const [eqSummary, setEqSummary] = useState<Record<string, number>>({
    available: 0,
    on_site: 0,
    maintenance: 0,
  });

  const [contracts, setContracts] = useState<Array<{ id: number; title: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<{ kind: 'team' | 'equipment'; id: number } | null>(null);

  // Team form
  const [showTeamForm, setShowTeamForm] = useState(false);
  const [editingMemberId, setEditingMemberId] = useState<number | null>(null);
  const [teamForm, setTeamForm] = useState({
    name: '',
    trade: 'mason',
    phone: '',
    daily_rate_pkr: '',
    contract_id: '',
    active: true,
  });

  // Equipment form
  const [showEqForm, setShowEqForm] = useState(false);
  const [editingEqId, setEditingEqId] = useState<number | null>(null);
  const [eqForm, setEqForm] = useState({
    name: '',
    kind: '',
    owned: true,
    status: 'available' as 'available' | 'on_site' | 'maintenance',
    contract_id: '',
    notes: '',
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [tRes, eRes, cRes] = await Promise.all([
        release2Api.getTeam(),
        release2Api.getEquipment(),
        proWorkApi.myContracts().catch(() => ({ items: [] })),
      ]);
      setMembers(Array.isArray(tRes?.members) ? tRes.members : []);
      if (Array.isArray(tRes?.trades) && tRes.trades.length > 0) setTrades(tRes.trades);
      setTeamSummary(tRes?.summary || { active: 0, daily_cost_pkr: 0, on_contracts: 0 });

      setEquipment(Array.isArray(eRes?.equipment) ? eRes.equipment : []);
      if (Array.isArray(eRes?.statuses) && eRes.statuses.length > 0) setStatuses(eRes.statuses);
      setEqSummary(eRes?.summary || { available: 0, on_site: 0, maintenance: 0 });

      const cList = Array.isArray(cRes?.items) ? cRes.items : [];
      setContracts(cList.map((c: any) => ({ id: Number(c.id), title: String(c.title || `Contract #${c.id}`) })));
    } catch (e: any) {
      setError(e?.message || 'Could not load team & equipment.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const contractTitle = (cid?: number | null) => {
    if (!cid) return 'Unassigned';
    return contracts.find((c) => c.id === Number(cid))?.title || `Contract #${cid}`;
  };

  const openAddMember = () => {
    setEditingMemberId(null);
    setTeamForm({ name: '', trade: trades[0] || 'mason', phone: '', daily_rate_pkr: '', contract_id: '', active: true });
    setShowTeamForm(true);
  };

  const openEditMember = (m: TeamMember) => {
    setEditingMemberId(m.id);
    setTeamForm({
      name: m.name || '',
      trade: m.trade || 'labour',
      phone: m.phone || '',
      daily_rate_pkr: String(m.daily_rate_pkr || 0),
      contract_id: m.contract_id ? String(m.contract_id) : '',
      active: Boolean(m.active),
    });
    setShowTeamForm(true);
  };

  const handleSaveMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!teamForm.name.trim()) return;
    setSaving(true);
    setToast(null);
    try {
      await release2Api.saveTeamMember({
        ...(editingMemberId ? { id: editingMemberId } : {}),
        name: teamForm.name.trim(),
        trade: teamForm.trade,
        phone: teamForm.phone.trim(),
        daily_rate_pkr: Math.max(0, Math.round(Number(teamForm.daily_rate_pkr) || 0)),
        contract_id: teamForm.contract_id ? Number(teamForm.contract_id) : null,
        active: teamForm.active,
      });
      setShowTeamForm(false);
      setToast({ type: 'success', msg: editingMemberId ? 'Team member updated.' : 'Team member added.' });
      await loadAll();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Could not save team member.' });
    } finally {
      setSaving(false);
    }
  };

  const toggleMemberActive = async (m: TeamMember) => {
    setToast(null);
    try {
      await release2Api.saveTeamMember({
        id: m.id,
        name: m.name,
        trade: m.trade,
        phone: m.phone || '',
        daily_rate_pkr: Number(m.daily_rate_pkr) || 0,
        contract_id: m.contract_id || null,
        active: !Boolean(m.active),
      });
      await loadAll();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Could not update status.' });
    }
  };

  const openAddEq = () => {
    setEditingEqId(null);
    setEqForm({ name: '', kind: '', owned: true, status: 'available', contract_id: '', notes: '' });
    setShowEqForm(true);
  };

  const openEditEq = (eq: EquipmentItem) => {
    setEditingEqId(eq.id);
    setEqForm({
      name: eq.name || '',
      kind: eq.kind || '',
      owned: Boolean(eq.owned),
      status: eq.status || 'available',
      contract_id: eq.contract_id ? String(eq.contract_id) : '',
      notes: eq.notes || '',
    });
    setShowEqForm(true);
  };

  const handleSaveEq = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!eqForm.name.trim()) return;
    setSaving(true);
    setToast(null);
    try {
      await release2Api.saveEquipment({
        ...(editingEqId ? { id: editingEqId } : {}),
        name: eqForm.name.trim(),
        kind: eqForm.kind.trim(),
        owned: eqForm.owned,
        status: eqForm.status,
        contract_id: eqForm.status === 'on_site' && eqForm.contract_id ? Number(eqForm.contract_id) : null,
        notes: eqForm.notes.trim(),
      });
      setShowEqForm(false);
      setToast({ type: 'success', msg: editingEqId ? 'Equipment updated.' : 'Equipment added.' });
      await loadAll();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Could not save equipment.' });
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (kind: 'team' | 'equipment', id: number) => {
    setToast(null);
    try {
      if (kind === 'team') await release2Api.deleteTeamMember(id);
      else await release2Api.deleteEquipment(id);
      setConfirmDelete(null);
      setToast({ type: 'success', msg: kind === 'team' ? 'Team member removed.' : 'Equipment removed.' });
      await loadAll();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Could not delete item.' });
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Team & Equipment"
        description="Manage your site crew roster, daily wages, and machinery assignments."
        actions={
          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setTab('team')}
                className={`min-h-[36px] px-3 rounded-[6px] cursor-pointer inline-flex items-center gap-1.5 ${
                  tab === 'team' ? 'bg-[var(--surface-2)] text-[var(--ink)] font-semibold' : 'text-[var(--muted)]'
                }`}
              >
                <Users className="h-3.5 w-3.5" /> Team ({members.length})
              </button>
              <button
                type="button"
                onClick={() => setTab('equipment')}
                className={`min-h-[36px] px-3 rounded-[6px] cursor-pointer inline-flex items-center gap-1.5 ${
                  tab === 'equipment'
                    ? 'bg-[var(--surface-2)] text-[var(--ink)] font-semibold'
                    : 'text-[var(--muted)]'
                }`}
              >
                <Wrench className="h-3.5 w-3.5" /> Equipment ({equipment.length})
              </button>
            </div>
            <Button
              variant="primary"
              size="sm"
              leftIcon={<Plus className="h-3.5 w-3.5" />}
              onClick={tab === 'team' ? openAddMember : openAddEq}
            >
              {tab === 'team' ? 'Add member' : 'Add equipment'}
            </Button>
          </div>
        }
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
        <Skeleton className="h-52 w-full rounded-[12px]" />
      ) : tab === 'team' ? (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Active Crew</p>
              <p className="font-display text-3xl text-[var(--ink)] tabular-nums mt-1">{teamSummary.active}</p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Active Daily Cost</p>
              <p className="font-display text-3xl text-[#C2E76B] tabular-nums mt-1">
                {formatPkr(teamSummary.daily_cost_pkr)}
              </p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Assigned to Sites</p>
              <p className="font-display text-3xl text-[var(--ink)] tabular-nums mt-1">{teamSummary.on_contracts}</p>
            </Card>
          </div>

          {showTeamForm && (
            <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
              <form onSubmit={(e) => void handleSaveMember(e)} className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-bold text-[var(--ink)]">
                    {editingMemberId ? 'Edit Team Member' : 'Add Team Member'}
                  </h2>
                  <button type="button" onClick={() => setShowTeamForm(false)} className="text-[var(--muted)]">
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3 text-xs">
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Name</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Tariq Mahmood"
                      value={teamForm.name}
                      onChange={(e) => setTeamForm((p) => ({ ...p, name: e.target.value }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Trade</label>
                    <select
                      value={teamForm.trade}
                      onChange={(e) => setTeamForm((p) => ({ ...p, trade: e.target.value }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    >
                      {trades.map((t) => (
                        <option key={t} value={t}>
                          {formatLabel(t)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Phone</label>
                    <input
                      type="text"
                      placeholder="0300-1234567"
                      value={teamForm.phone}
                      onChange={(e) => setTeamForm((p) => ({ ...p, phone: e.target.value }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Daily Rate (PKR)</label>
                    <input
                      type="number"
                      min={0}
                      placeholder="3500"
                      value={teamForm.daily_rate_pkr}
                      onChange={(e) => setTeamForm((p) => ({ ...p, daily_rate_pkr: e.target.value }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Assign to Contract</label>
                    <select
                      value={teamForm.contract_id}
                      onChange={(e) => setTeamForm((p) => ({ ...p, contract_id: e.target.value }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    >
                      <option value="">Unassigned</option>
                      {contracts.map((c) => (
                        <option key={c.id} value={String(c.id)}>
                          {c.title}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="flex items-center justify-between pt-1">
                  <label className="inline-flex items-center gap-2 text-xs text-[var(--ink)] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={teamForm.active}
                      onChange={(e) => setTeamForm((p) => ({ ...p, active: e.target.checked }))}
                    />
                    Active on roster
                  </label>
                  <div className="flex items-center gap-2">
                    <Button type="button" variant="ghost" size="sm" onClick={() => setShowTeamForm(false)}>
                      Cancel
                    </Button>
                    <Button type="submit" variant="primary" size="sm" loading={saving}>
                      {editingMemberId ? 'Save changes' : 'Add member'}
                    </Button>
                  </div>
                </div>
              </form>
            </Card>
          )}

          {members.length === 0 ? (
            <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
              <EmptyState
                icon={<Users className="h-5 w-5" />}
                title="No team members yet"
                description="Add your masons, steel fixers, supervisors, and tradespeople to track daily site labour."
                action={
                  <Button variant="primary" size="sm" onClick={openAddMember}>
                    Add member
                  </Button>
                }
              />
            </Card>
          ) : (
            <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-[var(--border)] text-[var(--muted)] uppercase tracking-wider text-[10px]">
                      <th className="py-3 px-4">Name</th>
                      <th className="py-3 px-4">Trade</th>
                      <th className="py-3 px-4">Phone</th>
                      <th className="py-3 px-4">Daily Rate</th>
                      <th className="py-3 px-4">Contract</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {members.map((m) => {
                      const isActive = Boolean(m.active);
                      return (
                        <tr key={m.id} className="hover:bg-[var(--surface-2)]">
                          <td className="py-3 px-4 font-semibold text-[var(--ink)]">{m.name}</td>
                          <td className="py-3 px-4 text-[var(--muted)]">{formatLabel(m.trade)}</td>
                          <td className="py-3 px-4 font-mono text-[var(--muted)]">{m.phone || '—'}</td>
                          <td className="py-3 px-4 font-mono tabular-nums text-[var(--ink)]">
                            {formatPkr(m.daily_rate_pkr)}
                          </td>
                          <td className="py-3 px-4 text-[var(--muted)]">{contractTitle(m.contract_id)}</td>
                          <td className="py-3 px-4">
                            <button
                              type="button"
                              onClick={() => void toggleMemberActive(m)}
                              className="cursor-pointer"
                              title="Toggle active status"
                            >
                              <Badge tone={isActive ? 'success' : 'neutral'}>{isActive ? 'Active' : 'Inactive'}</Badge>
                            </button>
                          </td>
                          <td className="py-3 px-4 text-right">
                            {confirmDelete?.kind === 'team' && confirmDelete.id === m.id ? (
                              <span className="inline-flex items-center gap-1.5">
                                <Button variant="danger" size="sm" onClick={() => void handleDelete('team', m.id)}>
                                  Confirm
                                </Button>
                                <Button variant="ghost" size="sm" onClick={() => setConfirmDelete(null)}>
                                  Cancel
                                </Button>
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1">
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => openEditMember(m)}
                                  aria-label={`Edit ${m.name}`}
                                >
                                  <Pencil className="h-3.5 w-3.5" />
                                </Button>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={() => setConfirmDelete({ kind: 'team', id: m.id })}
                                  aria-label={`Delete ${m.name}`}
                                >
                                  <Trash2 className="h-3.5 w-3.5 text-red-400" />
                                </Button>
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Available</p>
              <p className="font-display text-3xl text-[#C2E76B] tabular-nums mt-1">{eqSummary.available ?? 0}</p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">On Site</p>
              <p className="font-display text-3xl text-[var(--ink)] tabular-nums mt-1">{eqSummary.on_site ?? 0}</p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Maintenance</p>
              <p className="font-display text-3xl text-[var(--ink)] tabular-nums mt-1">{eqSummary.maintenance ?? 0}</p>
            </Card>
          </div>

          {showEqForm && (
            <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
              <form onSubmit={(e) => void handleSaveEq(e)} className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-bold text-[var(--ink)]">
                    {editingEqId ? 'Edit Equipment' : 'Add Equipment'}
                  </h2>
                  <button type="button" onClick={() => setShowEqForm(false)} className="text-[var(--muted)]">
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3 text-xs">
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Name</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Concrete Mixer 1-Bag"
                      value={eqForm.name}
                      onChange={(e) => setEqForm((p) => ({ ...p, name: e.target.value }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Kind</label>
                    <input
                      type="text"
                      placeholder="e.g. Mixer / Vibrator"
                      value={eqForm.kind}
                      onChange={(e) => setEqForm((p) => ({ ...p, kind: e.target.value }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Ownership</label>
                    <select
                      value={eqForm.owned ? 'owned' : 'rented'}
                      onChange={(e) => setEqForm((p) => ({ ...p, owned: e.target.value === 'owned' }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    >
                      <option value="owned">Owned</option>
                      <option value="rented">Rented</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Status</label>
                    <select
                      value={eqForm.status}
                      onChange={(e) =>
                        setEqForm((p) => ({
                          ...p,
                          status: e.target.value as 'available' | 'on_site' | 'maintenance',
                        }))
                      }
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                    >
                      {statuses.map((s) => (
                        <option key={s} value={s}>
                          {formatLabel(s)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] text-[var(--muted)] mb-1">Site Contract (if on site)</label>
                    <select
                      disabled={eqForm.status !== 'on_site'}
                      value={eqForm.status === 'on_site' ? eqForm.contract_id : ''}
                      onChange={(e) => setEqForm((p) => ({ ...p, contract_id: e.target.value }))}
                      className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)] disabled:opacity-50"
                    >
                      <option value="">Select contract</option>
                      {contracts.map((c) => (
                        <option key={c.id} value={String(c.id)}>
                          {c.title}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div>
                  <label className="block text-[11px] text-[var(--muted)] mb-1">Notes</label>
                  <input
                    type="text"
                    placeholder="Service schedule, rental terms, serial number..."
                    value={eqForm.notes}
                    onChange={(e) => setEqForm((p) => ({ ...p, notes: e.target.value }))}
                    className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
                  />
                </div>
                <div className="flex justify-end gap-2">
                  <Button type="button" variant="ghost" size="sm" onClick={() => setShowEqForm(false)}>
                    Cancel
                  </Button>
                  <Button type="submit" variant="primary" size="sm" loading={saving}>
                    {editingEqId ? 'Save changes' : 'Add equipment'}
                  </Button>
                </div>
              </form>
            </Card>
          )}

          {equipment.length === 0 ? (
            <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
              <EmptyState
                icon={<Wrench className="h-5 w-5" />}
                title="No equipment listed yet"
                description="Track mixers, scaffolding, compactors, and rented tools across your sites."
                action={
                  <Button variant="primary" size="sm" onClick={openAddEq}>
                    Add equipment
                  </Button>
                }
              />
            </Card>
          ) : (
            <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-[var(--border)] text-[var(--muted)] uppercase tracking-wider text-[10px]">
                      <th className="py-3 px-4">Equipment</th>
                      <th className="py-3 px-4">Kind</th>
                      <th className="py-3 px-4">Ownership</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4">Site Contract</th>
                      <th className="py-3 px-4">Notes</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {equipment.map((eq) => (
                      <tr key={eq.id} className="hover:bg-[var(--surface-2)]">
                        <td className="py-3 px-4 font-semibold text-[var(--ink)]">{eq.name}</td>
                        <td className="py-3 px-4 text-[var(--muted)]">{eq.kind || '—'}</td>
                        <td className="py-3 px-4 text-[var(--ink)]">{eq.owned ? 'Owned' : 'Rented'}</td>
                        <td className="py-3 px-4">
                          <Badge
                            tone={
                              eq.status === 'available'
                                ? 'success'
                                : eq.status === 'on_site'
                                ? 'warning'
                                : 'danger'
                            }
                          >
                            {formatLabel(eq.status)}
                          </Badge>
                        </td>
                        <td className="py-3 px-4 text-[var(--muted)]">
                          {eq.status === 'on_site' ? contractTitle(eq.contract_id) : '—'}
                        </td>
                        <td className="py-3 px-4 text-[var(--muted)] max-w-[220px] truncate">{eq.notes || '—'}</td>
                        <td className="py-3 px-4 text-right">
                          {confirmDelete?.kind === 'equipment' && confirmDelete.id === eq.id ? (
                            <span className="inline-flex items-center gap-1.5">
                              <Button variant="danger" size="sm" onClick={() => void handleDelete('equipment', eq.id)}>
                                Confirm
                              </Button>
                              <Button variant="ghost" size="sm" onClick={() => setConfirmDelete(null)}>
                                Cancel
                              </Button>
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => openEditEq(eq)}
                                aria-label={`Edit ${eq.name}`}
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => setConfirmDelete({ kind: 'equipment', id: eq.id })}
                                aria-label={`Delete ${eq.name}`}
                              >
                                <Trash2 className="h-3.5 w-3.5 text-red-400" />
                              </Button>
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
};
