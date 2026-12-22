import React, { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown, Columns3, Download } from 'lucide-react';
import { Button, Card, Skeleton } from '../../../design-system';

export interface DataTableColumn<T> {
  key: string;
  header: string;
  align?: 'left' | 'right';
  sortable?: boolean;
  hideable?: boolean;
  exportValue?: (row: T) => string | number;
  render: (row: T) => React.ReactNode;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  loading = false,
  emptyText = 'No records found.',
  page,
  pageSize,
  total,
  sort,
  onSortChange,
  onPageChange,
  onRowClick,
  selectable = false,
  selectedKeys,
  onSelectionChange,
  bulkActions,
  exportFilename,
}: {
  columns: DataTableColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  loading?: boolean;
  emptyText?: string;
  page?: number;
  pageSize?: number;
  total?: number;
  sort?: string;
  onSortChange?: (nextSort: string) => void;
  onPageChange?: (nextPage: number) => void;
  onRowClick?: (row: T) => void;
  selectable?: boolean;
  selectedKeys?: string[];
  onSelectionChange?: (keys: string[]) => void;
  bulkActions?: React.ReactNode;
  exportFilename?: string;
}) {
  const [hiddenCols, setHiddenCols] = useState<string[]>([]);
  const [colMenuOpen, setColMenuOpen] = useState(false);
  const [compact, setCompact] = useState(false);
  const [focusedIndex, setFocusedIndex] = useState<number>(-1);

  const visibleColumns = useMemo(
    () => columns.filter((c) => !hiddenCols.includes(c.key)),
    [columns, hiddenCols]
  );

  const selectedSet = useMemo(() => new Set(selectedKeys || []), [selectedKeys]);

  const toggleAll = () => {
    if (!onSelectionChange) return;
    if (rows.length > 0 && rows.every((r) => selectedSet.has(rowKey(r)))) {
      onSelectionChange([]);
    } else {
      onSelectionChange(rows.map((r) => rowKey(r)));
    }
  };

  const toggleOne = (key: string) => {
    if (!onSelectionChange) return;
    if (selectedSet.has(key)) {
      onSelectionChange((selectedKeys || []).filter((k) => k !== key));
    } else {
      onSelectionChange([...(selectedKeys || []), key]);
    }
  };

  const handleSort = (colKey: string) => {
    if (!onSortChange) return;
    if (sort === `${colKey}:asc`) onSortChange(`${colKey}:desc`);
    else if (sort === `${colKey}:desc`) onSortChange('');
    else onSortChange(`${colKey}:asc`);
  };

  const handleExportCurrentCsv = () => {
    const headerRow = visibleColumns.map((c) => `"${c.header.replace(/"/g, '""')}"`).join(',');
    const bodyRows = rows.map((r) =>
      visibleColumns
        .map((c) => {
          const val = c.exportValue ? c.exportValue(r) : '';
          return `"${String(val).replace(/"/g, '""')}"`;
        })
        .join(',')
    );
    const csv = [headerRow, ...bodyRows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = exportFilename || 'admin-export.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <Card padding="md" className="space-y-2 rounded-[12px]">
        {[1, 2, 3, 4].map((i) => (
          <Skeleton key={i} className="h-10 w-full" />
        ))}
      </Card>
    );
  }

  if (rows.length === 0) {
    return (
      <Card padding="lg" className="text-center text-xs text-[var(--text-2)] rounded-[12px] bg-[var(--surface-1)]">
        {emptyText}
      </Card>
    );
  }

  const totalPages =
    typeof total === 'number' && typeof pageSize === 'number' && pageSize > 0
      ? Math.max(1, Math.ceil(total / pageSize))
      : 1;

  const cellPad = compact ? 'px-3 py-1.5' : 'px-4 py-3';

  return (
    <div className="space-y-3">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2">
          {selectable && selectedSet.size > 0 && (
            <div className="flex items-center gap-2 px-2.5 py-1 rounded-[8px] bg-[var(--accent-soft)] text-[var(--primary)] font-medium">
              <span>{selectedSet.size} selected</span>
              {bulkActions}
            </div>
          )}
        </div>
        <div className="flex items-center gap-2 relative">
          <button
            type="button"
            onClick={() => setCompact((v) => !v)}
            className="px-2.5 py-1 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[11px] font-medium text-[var(--ink)] hover:bg-[var(--surface-2)] cursor-pointer"
          >
            {compact ? 'Comfortable' : 'Compact'}
          </button>
          <div className="relative">
            <button
              type="button"
              onClick={() => setColMenuOpen((v) => !v)}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[11px] font-medium text-[var(--ink)] hover:bg-[var(--surface-2)] cursor-pointer"
            >
              <Columns3 className="h-3.5 w-3.5" aria-hidden="true" />
              Columns
            </button>
            {colMenuOpen && (
              <div className="absolute right-0 mt-1 w-48 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] shadow-lg p-2 z-20 space-y-1">
                {columns.map((c) => (
                  <label key={c.key} className="flex items-center gap-2 text-xs text-ink-900 cursor-pointer py-0.5">
                    <input
                      type="checkbox"
                      checked={!hiddenCols.includes(c.key)}
                      onChange={() =>
                        setHiddenCols((prev) =>
                          prev.includes(c.key) ? prev.filter((k) => k !== c.key) : [...prev, c.key]
                        )
                      }
                    />
                    {c.header}
                  </label>
                ))}
              </div>
            )}
          </div>
          {exportFilename && (
            <button
              type="button"
              onClick={handleExportCurrentCsv}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[11px] font-medium text-[var(--ink)] hover:bg-[var(--surface-2)] cursor-pointer"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              CSV
            </button>
          )}
        </div>
      </div>

      {/* Desktop Table */}
      <Card padding="none" className="hidden md:block overflow-x-auto rounded-[12px] border-[var(--border)] bg-[var(--surface-1)]">
        <table className="w-full text-xs text-left border-collapse">
          <thead className="sticky top-0 bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--text-2)] uppercase text-[10px] tracking-wide">
            <tr>
              {selectable && (
                <th className={`${cellPad} w-8`}>
                  <input
                    type="checkbox"
                    aria-label="Select all rows"
                    checked={rows.length > 0 && rows.every((r) => selectedSet.has(rowKey(r)))}
                    onChange={toggleAll}
                  />
                </th>
              )}
              {visibleColumns.map((col) => {
                const isAsc = sort === `${col.key}:asc`;
                const isDesc = sort === `${col.key}:desc`;
                return (
                  <th
                    key={col.key}
                    className={`${cellPad} font-semibold whitespace-nowrap ${
                      col.align === 'right' ? 'text-right' : 'text-left'
                    }`}
                  >
                    {col.sortable && onSortChange ? (
                      <button
                        type="button"
                        onClick={() => handleSort(col.key)}
                        className="inline-flex items-center gap-1 hover:text-ink-900 cursor-pointer"
                      >
                        {col.header}
                        {isAsc ? (
                          <ArrowUp className="h-3 w-3" />
                        ) : isDesc ? (
                          <ArrowDown className="h-3 w-3" />
                        ) : (
                          <ArrowUpDown className="h-3 w-3 opacity-50" />
                        )}
                      </button>
                    ) : (
                      col.header
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {rows.map((row, idx) => {
              const key = rowKey(row);
              return (
                <tr
                  key={key}
                  tabIndex={onRowClick ? 0 : undefined}
                  onFocus={() => setFocusedIndex(idx)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  onKeyDown={
                    onRowClick
                      ? (e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            onRowClick(row);
                          } else if (e.key === 'ArrowDown' && idx + 1 < rows.length) {
                            e.preventDefault();
                            const next = e.currentTarget.nextElementSibling as HTMLElement | null;
                            next?.focus();
                          } else if (e.key === 'ArrowUp' && idx > 0) {
                            e.preventDefault();
                            const prev = e.currentTarget.previousElementSibling as HTMLElement | null;
                            prev?.focus();
                          }
                        }
                      : undefined
                  }
                  className={`bg-[var(--surface-1)] ${
                    onRowClick ? 'hover:bg-[var(--surface-2)] cursor-pointer focus:bg-[var(--surface-2)] focus:outline-none' : ''
                  } ${focusedIndex === idx ? 'ring-1 ring-inset ring-[var(--primary)]/30' : ''}`}
                >
                  {selectable && (
                    <td className={cellPad} onClick={(e) => e.stopPropagation()}>
                      <input
                        type="checkbox"
                        aria-label={`Select row ${key}`}
                        checked={selectedSet.has(key)}
                        onChange={() => toggleOne(key)}
                      />
                    </td>
                  )}
                  {visibleColumns.map((col) => (
                    <td key={col.key} className={`${cellPad} ${col.align === 'right' ? 'text-right' : 'text-left'}`}>
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </Card>

      {/* Mobile Stacked Cards */}
      <div className="md:hidden space-y-2.5">
        {rows.map((row) => (
          <Card
            key={rowKey(row)}
            padding="md"
            onClick={onRowClick ? () => onRowClick(row) : undefined}
            className={`rounded-[12px] bg-[var(--surface-1)] space-y-2 ${onRowClick ? 'cursor-pointer' : ''}`}
          >
            {visibleColumns.map((col) => (
              <div key={col.key} className="flex items-start justify-between gap-3 text-xs">
                <span className="text-[11px] font-semibold text-[var(--text-2)] shrink-0">{col.header}</span>
                <div className="text-right min-w-0">{col.render(row)}</div>
              </div>
            ))}
          </Card>
        ))}
      </div>

      {/* Pagination */}
      {typeof page === 'number' && onPageChange && totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-[var(--text-2)] pt-1">
          <span>
            Page <strong className="text-ink-900">{page}</strong> of <strong className="text-ink-900">{totalPages}</strong>
            {typeof total === 'number' ? ` (${total.toLocaleString('en-PK')} total)` : ''}
          </span>
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
              Previous
            </Button>
            <Button variant="secondary" size="sm" disabled={page >= totalPages} onClick={() => onPageChange(page + 1)}>
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
