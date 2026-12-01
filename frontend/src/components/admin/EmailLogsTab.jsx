import React, { useEffect, useState, useCallback } from 'react';
import { Mail, RefreshCw, Search, RotateCcw, ChevronLeft, ChevronRight } from 'lucide-react';
import { emailsApi } from '../../api';

export function EmailLogsTab() {
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState({ total: 0, sent: 0, failed: 0, mocked: 0, active_provider: 'smtp' });
  const [loading, setLoading] = useState(false);
  const [retryingId, setRetryingId] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [statusFilter, setStatusFilter] = useState('');
  const [recipientSearch, setRecipientSearch] = useState('');
  const [page, setPage] = useState(0);
  const pageSize = 25;

  const loadSummary = useCallback(async () => {
    try {
      const data = await emailsApi.getSummary();
      setSummary(data);
    } catch {
      // Non-critical summary fallback
    }
  }, []);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await emailsApi.getLogs({
        status: statusFilter,
        recipient: recipientSearch.trim(),
        limit: pageSize,
        skip: page * pageSize,
      });
      setLogs(data.items || []);
      setTotal(data.total || 0);
    } catch (err) {
      setError(err.message || 'Unable to load email logs');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, recipientSearch, page]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  const handleRetry = async (logId) => {
    setRetryingId(logId);
    setError('');
    setNotice('');
    try {
      const res = await emailsApi.retryLog(logId);
      setNotice(res.message || 'Email re-dispatched successfully.');
      await Promise.all([loadSummary(), loadLogs()]);
    } catch (err) {
      setError(err.message || 'Retry failed');
    } finally {
      setRetryingId(null);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const getStatusStyle = (st) => {
    if (st === 'sent') {
      return { bg: 'rgba(16, 185, 129, 0.16)', color: '#34d399', border: 'rgba(16, 185, 129, 0.4)' };
    }
    if (st === 'failed') {
      return { bg: 'rgba(239, 68, 68, 0.18)', color: '#fca5a5', border: 'rgba(239, 68, 68, 0.45)' };
    }
    return { bg: 'rgba(241, 163, 42, 0.14)', color: 'var(--color-primary)', border: 'rgba(241, 163, 42, 0.35)' };
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ color: 'var(--color-white)', margin: 0, fontSize: '1.6rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Mail size={22} style={{ color: 'var(--color-primary)' }} /> Email Delivery Pipeline
          </h2>
          <p style={{ color: '#f0ceb3', fontSize: '0.9rem', marginTop: '4px' }}>
            Transactional delivery tracking, retry controls, and provider status (Active Transport: <strong style={{ color: 'var(--color-primary)', textTransform: 'uppercase' }}>{summary.active_provider}</strong>).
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

      {/* Summary Strip */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.85rem', marginBottom: '1.25rem' }}>
        {[
          { label: 'Total Logged', value: summary.total || 0, color: '#f0ceb3' },
          { label: 'Delivered (Sent)', value: summary.sent || 0, color: '#34d399' },
          { label: 'Failed', value: summary.failed || 0, color: '#fca5a5' },
          { label: 'Mocked (Dev)', value: summary.mocked || 0, color: 'var(--color-primary)' },
        ].map((card) => (
          <div key={card.label} className="glass-panel" style={{ padding: '1rem', borderRadius: '12px', border: '1px solid rgba(241,163,42,0.18)' }}>
            <div style={{ fontSize: '0.78rem', color: '#94a3b8', textTransform: 'uppercase', letterSpacing: '0.04em' }}>{card.label}</div>
            <div style={{ fontSize: '1.5rem', fontWeight: 800, color: card.color, marginTop: '4px' }}>{card.value}</div>
          </div>
        ))}
      </div>

      {/* Filters */}
      <div className="glass-panel" style={{ padding: '1rem', borderRadius: '12px', marginBottom: '1.25rem', display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}>
        <div style={{ position: 'relative', flex: '1 1 220px', minWidth: '180px' }}>
          <Search size={15} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)', color: '#94a3b8' }} />
          <input
            type="text"
            value={recipientSearch}
            onChange={(e) => { setRecipientSearch(e.target.value); setPage(0); }}
            placeholder="Filter by recipient email..."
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
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value); setPage(0); }}
          style={{
            flex: '0 1 180px',
            padding: '9px 12px',
            borderRadius: '8px',
            background: '#2c050d',
            border: '1px solid rgba(241,163,42,0.25)',
            color: '#f0ceb3',
            fontSize: '0.86rem',
            outline: 'none',
          }}
        >
          <option value="">All Statuses</option>
          <option value="sent">Sent</option>
          <option value="failed">Failed</option>
          <option value="mocked">Mocked</option>
        </select>
      </div>

      {notice && (
        <div style={{ padding: '12px 16px', borderRadius: '8px', background: 'rgba(16,185,129,0.14)', border: '1px solid rgba(16,185,129,0.4)', color: '#6ee7b7', marginBottom: '1rem', fontSize: '0.88rem' }}>
          {notice}
        </div>
      )}

      {error && (
        <div style={{ padding: '12px 16px', borderRadius: '8px', background: 'rgba(239,68,68,0.15)', border: '1px solid rgba(239,68,68,0.4)', color: '#fca5a5', marginBottom: '1rem', fontSize: '0.88rem' }}>
          {error}
        </div>
      )}

      <div className="glass-panel" style={{ borderRadius: '14px', overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: '780px' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid rgba(241,163,42,0.2)' }}>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Timestamp</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Recipient</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Subject</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Provider</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Status</th>
              <th style={{ padding: '12px 14px', textAlign: 'left', color: 'var(--color-primary)', fontSize: '0.8rem', textTransform: 'uppercase' }}>Notes / Action</th>
            </tr>
          </thead>
          <tbody>
            {loading && logs.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '2.5rem', textAlign: 'center', color: '#94a3b8' }}>Loading email delivery logs...</td>
              </tr>
            ) : logs.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '2.5rem', textAlign: 'center', color: '#94a3b8' }}>No email delivery logs recorded yet.</td>
              </tr>
            ) : (
              logs.map((item) => {
                const st = getStatusStyle(item.status);
                return (
                  <tr key={item.id} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                    <td style={{ padding: '11px 14px', fontSize: '0.8rem', color: '#cbd5e1', whiteSpace: 'nowrap' }}>
                      {item.created_at ? new Date(item.created_at).toLocaleString() : '-'}
                    </td>
                    <td style={{ padding: '11px 14px', fontSize: '0.84rem', color: '#fff', fontWeight: 600 }}>
                      {item.to_email}
                    </td>
                    <td style={{ padding: '11px 14px', fontSize: '0.82rem', color: '#f0ceb3', maxWidth: '280px' }}>
                      <div>{item.subject}</div>
                      {item.is_sensitive && (
                        <span style={{ fontSize: '0.7rem', color: '#94a3b8' }}>Credential payload redacted</span>
                      )}
                    </td>
                    <td style={{ padding: '11px 14px', fontSize: '0.8rem', color: '#cbd5e1', textTransform: 'uppercase' }}>
                      {item.provider} ({item.attempts || 1}x)
                    </td>
                    <td style={{ padding: '11px 14px' }}>
                      <span
                        style={{
                          fontSize: '0.75rem',
                          fontWeight: 700,
                          padding: '3px 9px',
                          borderRadius: '6px',
                          background: st.bg,
                          color: st.color,
                          border: `1px solid ${st.border}`,
                          textTransform: 'uppercase',
                        }}
                      >
                        {item.status}
                      </span>
                    </td>
                    <td style={{ padding: '11px 14px', fontSize: '0.78rem', color: '#cbd5e1' }}>
                      {item.error && (
                        <div style={{ color: '#fca5a5', marginBottom: '4px', maxWidth: '240px', wordBreak: 'break-word' }}>
                          {item.error}
                        </div>
                      )}
                      {item.can_retry && (
                        <button
                          type="button"
                          onClick={() => handleRetry(item.id)}
                          disabled={retryingId === item.id}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '5px',
                            padding: '5px 10px',
                            borderRadius: '6px',
                            background: 'rgba(241, 163, 42, 0.16)',
                            border: '1px solid rgba(241, 163, 42, 0.4)',
                            color: 'var(--color-primary)',
                            fontSize: '0.76rem',
                            fontWeight: 700,
                            cursor: retryingId === item.id ? 'not-allowed' : 'pointer',
                          }}
                        >
                          <RotateCcw size={12} />
                          <span>{retryingId === item.id ? 'Retrying...' : 'Retry'}</span>
                        </button>
                      )}
                      {item.retried_success && (
                        <span style={{ color: '#34d399', fontSize: '0.75rem' }}>Retried successfully</span>
                      )}
                      {!item.error && !item.can_retry && !item.retried_success && '-'}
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
