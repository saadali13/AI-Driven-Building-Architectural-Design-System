import React, { useEffect, useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import { proWorkApi } from '../../services/proWorkApi';

export interface ClientOption {
  id: number;
  name: string;
  email?: string;
  source: string;
}

export interface ClientPickerProps {
  value: string;
  onChange: (clientId: string) => void;
  className?: string;
}

export const ClientPicker: React.FC<ClientPickerProps> = ({ value, onChange, className = '' }) => {
  const [clients, setClients] = useState<ClientOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');

  useEffect(() => {
    let alive = true;
    proWorkApi
      .listClients()
      .then((res) => {
        if (alive) setClients(Array.isArray(res.items) ? res.items : []);
      })
      .catch(() => {
        if (alive) setClients([]);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return clients;
    return clients.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        (c.email || '').toLowerCase().includes(q) ||
        String(c.id).includes(q)
    );
  }, [clients, query]);

  return (
    <div className={`space-y-1.5 ${className}`}>
      <div className="relative">
        <Search className="h-3.5 w-3.5 text-[var(--muted)] absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={loading ? 'Loading clients...' : 'Search client by name or email...'}
          aria-label="Search client"
          className="w-full min-h-[38px] pl-8 pr-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
        />
      </div>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-label="Select client"
        disabled={loading || clients.length === 0}
        className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
      >
        <option value="">
          {loading
            ? 'Loading clients...'
            : clients.length === 0
            ? 'No clients from contracts or bids yet'
            : filtered.length === 0
            ? 'No matching clients'
            : 'Select a client...'}
        </option>
        {filtered.map((c) => (
          <option key={c.id} value={String(c.id)}>
            {c.name}{c.email ? ` (${c.email})` : ''} · via {c.source}
          </option>
        ))}
      </select>
    </div>
  );
};
