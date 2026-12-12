import React from 'react';

export function ClassProgressBar({ progress, label = 'Course Classes Progress', compact = false }) {
  const total = progress?.total_classes ?? progress?.total_planned ?? 24;
  const completed = progress?.completed_classes ?? progress?.conducted ?? 0;
  const remaining = progress?.remaining_classes ?? progress?.remaining ?? Math.max(0, total - completed);
  const percent = progress?.progress_percent ?? Math.min(100, Math.round((completed / Math.max(1, total)) * 100));

  if (compact) {
    return (
      <div style={{ marginTop: '0.55rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.75rem', marginBottom: '4px', gap: '8px' }}>
          <span style={{ color: '#f0ceb3', fontWeight: 500, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {label}
          </span>
          <span style={{ color: 'var(--color-primary)', fontWeight: 700, whiteSpace: 'nowrap' }}>
            {completed}/{total} ({remaining} remaining)
          </span>
        </div>
        <div style={{ height: '6px', backgroundColor: 'rgba(255, 255, 255, 0.1)', borderRadius: '4px', overflow: 'hidden' }}>
          <div
            style={{
              width: `${Math.min(100, Math.max(0, percent))}%`,
              height: '100%',
              background: 'linear-gradient(90deg, #690e1f 0%, #f1a32a 100%)',
              borderRadius: '4px',
              transition: 'width 0.3s ease',
            }}
          />
        </div>
      </div>
    );
  }

  return (
    <div
      style={{
        padding: '1rem 1.25rem',
        borderRadius: '10px',
        background: 'rgba(44, 5, 13, 0.55)',
        border: '1px solid rgba(241, 163, 42, 0.22)',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem', flexWrap: 'wrap', gap: '0.5rem' }}>
        <span style={{ fontSize: '0.82rem', fontWeight: 700, color: '#fff', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
          {label}
        </span>
        <span style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--color-primary)' }}>
          {percent}% Complete
        </span>
      </div>

      <div style={{ height: '8px', backgroundColor: 'rgba(255, 255, 255, 0.1)', borderRadius: '999px', overflow: 'hidden', marginBottom: '0.75rem' }}>
        <div
          style={{
            width: `${Math.min(100, Math.max(0, percent))}%`,
            height: '100%',
            background: 'linear-gradient(90deg, #690e1f 0%, #f1a32a 100%)',
            borderRadius: '999px',
            transition: 'width 0.3s ease',
          }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.6rem', textAlign: 'center' }}>
        <div style={{ padding: '0.45rem', borderRadius: '6px', background: 'rgba(255,255,255,0.04)' }}>
          <div style={{ fontSize: '0.7rem', color: '#f0ceb3' }}>Total Classes</div>
          <div style={{ fontSize: '1.05rem', fontWeight: 700, color: '#fff' }}>{total}</div>
        </div>
        <div style={{ padding: '0.45rem', borderRadius: '6px', background: 'rgba(241, 163, 42, 0.08)' }}>
          <div style={{ fontSize: '0.7rem', color: '#f0ceb3' }}>Completed</div>
          <div style={{ fontSize: '1.05rem', fontWeight: 700, color: 'var(--color-primary)' }}>{completed}</div>
        </div>
        <div style={{ padding: '0.45rem', borderRadius: '6px', background: 'rgba(105, 14, 31, 0.35)' }}>
          <div style={{ fontSize: '0.7rem', color: '#f0ceb3' }}>Remaining</div>
          <div style={{ fontSize: '1.05rem', fontWeight: 700, color: '#fdfdfd' }}>{remaining}</div>
        </div>
      </div>
    </div>
  );
}
