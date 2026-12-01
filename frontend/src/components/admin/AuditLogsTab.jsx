import React, { useEffect, useState, useCallback } from 'react';
import { Shield, RefreshCw, Search, ChevronLeft, ChevronRight } from 'lucide-react';
import { auditApi } from '../../api';

export function AuditLogsTab() {
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [actionsList, setActionsList] = useState([]);
  const [resourcesList, setResourcesList] = useState([]);

  const [actionFilter, setActionFilter] = useState('');
  const [resourceFilter, setResourceFilter] = useState('');
  const [actorSearch, setActorSearch] = useState('');
  const [page, setPage] = useState(0);
  const pageSize = 25;

  const loadSummary = useCallback(async () => {
    try {
      const sum = await auditApi.getSummary();
      setActionsList(sum.actions || []);
      setResourcesList(sum.resource_types || []);
    } catch {
      // Non-critical filter metadata
    }
  }, []);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await auditApi.getLogs({
        action: actionFilter,
        resource_type: resourceFilter,
        actor: actorSearch.trim(),
        limit: pageSize,
        skip: page * pageSize,
      });
      setLogs(data.items || []);
      setTotal(data.total || 0);
    } catch (err) {
      setError(err.message || 'Unable to load audit trail');
    } finally {
      setLoading(false);
    }
  }, [actionFilter, resourceFilter, actorSearch, page]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const formatDetails = (details) => {
    if (!details || Object.keys(details).length === 0) return '-';
    return Object.entries(details)
      .map(([k, v]) => `${k}: ${typeof v === 'object' ? JSON.stringify(v) : String(v)}`)
      .join(' | ');
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ color: 'var(--color-white)', margin: 0, fontSize: '1.6rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Shield size={22} style={{ color: 'var(--color-primary)' }} /> System Audit Trail
          </h2>
          <p style={{ color: '#f0ceb3', fontSize: '0.9rem', marginTop: '4px' }}>
            Immutable record of authentication, admission approvals, instructor lifecycle changes, and admin actions ({total} entries).
          </p>
        </div>

        <button
          type="button"
          onClick={() => { void loadSummary(); void loadLogs(); }}
          disabled={loading}
          className="glass-panel"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            padding: '8px 14px',
            borderRadius: '8px',
            border: '1px solid rgba(241, 163, 42, 0.35)',
            color: 'var(--color-primary)',
            cursor: loading ? 'not-allowed' : 'pointer',
            fontWeight: 600,
            fontSize: '0.85rem',
          }}
        >
          <RefreshCw size={15} />
          <span>{loading ? 'Refreshing...' : 'Refresh'}</span>
        </button>
      </div>

      {/* Filters */}
      <div className="glass-panel" style={{ padding: '1rem', borderRadius: '12px', marginBottom: '1.25rem', display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}>
        <div style={{ position: 'relative', flex: '1 1 200px', minWidth: '180px' }}>
          <Search size={15} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)', color: '#94a3b8' }} />
          <input
            type="text"
            value={actorSearch}
            onChange={(e) => { setActorSearch(e.target.value); setPage(0); }}
            placeholder="Filter by actor username or email..."
            style={{
              width: '100%',
              padding: '9px 12px 9px 34px',
              borderRadius: '8px',
              background: 'rgba(0,0,0,0.28)',
              border: '1px solid rgba(241,163,42,0.25)',
              color: '#fff',
              fontSize: '0.86rem',
              outline: 'none',
              boxSizing: 'border-box',
            }}
          />
        </div>

        <select
          value={actionFilter}
          onChange={(e) => { setActionFilter(e.target.value); setPage(0); }}
          style={{
            flex: '1 1 180px',
            padding: '9px 12px',
            borderRadius: '8px',
            background: '#2c050d',
            border: '1px solid rgba(241,163,42,0.25)',
            color: '#f0ceb3',
            fontSize: '0.86rem',
            outline: 'none',
          }}
        >
          <option value="">All Actions</option>
          {actionsList.map((act) => (
            <option key={act} value={act}>{act}</option>
          ))}
        </select>

        <select
          value={resourceFilter}
          onChange={(e) => { setResourceFilter(e.target.value); setPage(0); }}
          style={{
            flex: '1 1 160px',
            padding: '9px 12px',
            borderRadius: '8px',
            background: '#2c050d',
            border: '1px solid rgba(241,163,42,0.25)',
            color: '#f0ceb3',
            fontSize: '0.86rem',
            outline: 'none',
          }}
        >
          <option value="">All Resources</option>
          {resourcesList.map((res) => (
            <option key={res} value={res}>{res}</option>
          ))}
        </select>
      </div>

      {error && (
        <div style={{ padding: '12px 16px', borderRadius: '8px', background: 'rgba(239,68,68,0.15)', border: '1px solid rgba(239,68,68,0.4)', color: '#fca5a5', marginBottom: '1rem', fontSize: '0.88rem' }}>
          {error}
        </div>
      )}

      <div className="glass-panel" style={{ borderRadius: '14px', overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '760px' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid rgba(241,163,42,0.2)' }}>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Timestamp (UTC)</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Actor</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Action</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Resource</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Details</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>IP</th>
            </tr>
          </thead>
          <tbody>
            {loading && logs.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '2.5rem', textAlign: 'center', color: '#94a3b8' }}>Loading audit trail...</td>
              </tr>
            ) : logs.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '2.5rem', textAlign: 'center', color: '#94a3b8' }}>No audit entries match the current filters.</td>
              </tr>
            ) : (
              logs.map((entry) => {
                const isFailure = entry.status === 'failure';
                return (
                  <tr key={entry.id} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                    <td style={{ padding: '11px 14px', fontSize: '0.8rem', color: '#cbd5e1', whiteSpace: 'nowrap' }}>
                      {entry.created_at ? new Date(entry.created_at).toLocaleString() : '-'}
                    </td>
                    <td style={{ padding: '11px 14px', fontSize: '0.83rem' }}>
                      <div style={{ color: '#fff', fontWeight: 600 }}>{entry.actor_username || 'system'}</div>
                      <div style={{ color: '#94a3b8', fontSize: '0.74rem' }}>{entry.actor_role || 'system'}</div>
                    </td>
                    <td style={{ padding: '11px 14px' }}>
                      <span
                        style={{
                          fontSize: '0.76rem',
                          fontWeight: 700,
                          padding: '3px 8px',
                          borderRadius: '6px',
                          background: isFailure ? 'rgba(239,68,68,0.18)' : 'rgba(241,163,42,0.14)',
                          color: isFailure ? '#fca5a5' : 'var(--color-primary)',
                          border: `1px solid ${isFailure ? 'rgba(239,68,68,0.4)' : 'rgba(241,163,42,0.3)'}`,
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {entry.action}
                      </span>
                    </td>
                    <td style={{ padding: '11px 14px', fontSize: '0.8rem', color: '#f0ceb3' }}>
                      <div>{entry.resource_type}</div>
                      {entry.resource_id && (
                        <div style={{ color: '#94a3b8', fontSize: '0.72rem', fontFamily: 'monospace' }}>
                          {entry.resource_id}
                        </div>
                      )}
                    </td>
                    <td style={{ padding: '11px 14px', fontSize: '0.78rem', color: '#cbd5e1', maxWidth: '320px', wordBreak: 'break-word' }}>
                      {formatDetails(entry.details)}
                    </td>
                    <td style={{ padding: '11px 14px', fontSize: '0.78rem', color: '#94a3b8', fontFamily: 'monospace', whiteSpace: 'nowrap' }}>
                      {entry.ip_address || '-'}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '1rem', fontSize: '0.84rem', color: '#f0ceb3' }}>
        <span>Page {page + 1} of {totalPages}</span>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button
            type="button"
            disabled={page === 0 || loading}
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            className="glass-panel"
            style={{ padding: '6px 12px', borderRadius: '6px', border: '1px solid rgba(241,163,42,0.3)', color: '#fff', cursor: page === 0 ? 'not-allowed' : 'pointer', opacity: page === 0 ? 0.5 : 1, display: 'inline-flex', alignItems: 'center', gap: '4px' }}
          >
            <ChevronLeft size={14} /> Prev
          </button>
          <button
            type="button"
            disabled={page + 1 >= totalPages || loading}
            onClick={() => setPage((p) => p + 1)}
            className="glass-panel"
            style={{ padding: '6px 12px', borderRadius: '6px', border: '1px solid rgba(241,163,42,0.3)', color: '#fff', cursor: page + 1 >= totalPages ? 'not-allowed' : 'pointer', opacity: page + 1 >= totalPages ? 0.5 : 1, display: 'inline-flex', alignItems: 'center', gap: '4px' }}
          >
            Next <ChevronRight size={14} />
          </button>
        </div>
      </div>
    </div>
  );
}
