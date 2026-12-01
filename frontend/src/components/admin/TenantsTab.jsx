import React, { useEffect, useState, useCallback } from 'react';
import { Layers, Plus, RefreshCw, X, ArrowRight } from 'lucide-react';
import { tenantsApi } from '../../api';
import { getActiveTenantSlug, setActiveTenantSlug } from '../../api/client';

export function TenantsTab({ onTenantSwitch }) {
  const [tenants, setTenants] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [activeSlug, setActiveSlug] = useState(() => getActiveTenantSlug() || 'emam');

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [provisionedCreds, setProvisionedCreds] = useState(null);

  const [form, setForm] = useState({
    name: '',
    slug: '',
    contact_email: '',
    plan: 'standard',
    max_students: 250,
    max_instructors: 25,
    admin_username: '',
    admin_password: '',
  });

  const loadTenants = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await tenantsApi.getAll();
      setTenants(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err.message || 'Unable to load tenant workspaces');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTenants();
  }, [loadTenants]);

  const handleNameChange = (val) => {
    const suggestedSlug = val
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, 32);
    setForm((prev) => ({
      ...prev,
      name: val,
      slug: prev.slug ? prev.slug : suggestedSlug,
    }));
  };

  const handleCreateTenant = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    setNotice('');
    setProvisionedCreds(null);
    try {
      const payload = {
        name: form.name.trim(),
        slug: form.slug.trim().toLowerCase(),
        contact_email: form.contact_email.trim().toLowerCase(),
        plan: form.plan,
        max_students: Number(form.max_students) || 250,
        max_instructors: Number(form.max_instructors) || 25,
        admin_username: form.admin_username.trim() || undefined,
        admin_password: form.admin_password.trim() || undefined,
      };
      const res = await tenantsApi.create(payload);
      setProvisionedCreds(res.provisioned_admin || null);
      setNotice(res.message || 'Academy workspace provisioned.');
      setShowCreateModal(false);
      setForm({
        name: '',
        slug: '',
        contact_email: '',
        plan: 'standard',
        max_students: 250,
        max_instructors: 25,
        admin_username: '',
        admin_password: '',
      });
      await loadTenants();
    } catch (err) {
      setError(err.message || 'Failed to provision tenant');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleStatus = async (tenant) => {
    const nextStatus = tenant.status === 'active' ? 'suspended' : 'active';
    if (!confirm(`Change workspace status for ${tenant.name} to ${nextStatus}?`)) return;
    setError('');
    setNotice('');
    try {
      const res = await tenantsApi.updateStatus(tenant.slug, nextStatus);
      setNotice(res.message);
      await loadTenants();
    } catch (err) {
      setError(err.message || 'Failed to update status');
    }
  };

  const handleSwitchWorkspace = (slug) => {
    setActiveTenantSlug(slug);
    setActiveSlug(slug);
    setNotice(`Switched Super Admin oversight view to tenant workspace: ${slug}`);
    if (typeof onTenantSwitch === 'function') {
      onTenantSwitch(slug);
    }
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ color: 'var(--color-white)', margin: 0, fontSize: '1.6rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Layers size={22} style={{ color: 'var(--color-primary)' }} /> Multi-Tenant Academy Management
          </h2>
          <p style={{ color: '#f0ceb3', fontSize: '0.9rem', marginTop: '4px' }}>
            Provision isolated academy workspaces, manage tenant plans, and inspect per-tenant partitions (Active View: <strong style={{ color: 'var(--color-primary)' }}>{activeSlug}</strong>).
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={() => void loadTenants()}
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

          <button
            type="button"
            onClick={() => setShowCreateModal(true)}
            className="btn-primary"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '8px 16px',
              borderRadius: '8px',
              fontWeight: 600,
              fontSize: '0.86rem',
              cursor: 'pointer',
            }}
          >
            <Plus size={16} />
            <span>Provision New Academy</span>
          </button>
        </div>
      </div>

      {notice && (
        <div style={{ padding: '12px 16px', borderRadius: '8px', background: 'rgba(16,185,129,0.14)', border: '1px solid rgba(16,185,129,0.4)', color: '#6ee7b7', marginBottom: '1rem', fontSize: '0.88rem' }}>
          {notice}
        </div>
      )}

      {provisionedCreds && (
        <div className="glass-panel" style={{ padding: '1.1rem 1.35rem', borderRadius: '12px', border: '1px solid rgba(241,163,42,0.5)', background: 'rgba(105,14,31,0.4)', marginBottom: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
            <strong style={{ color: 'var(--color-primary)', fontSize: '0.92rem' }}>New Tenant Admin Credentials (Copy Now — Shown Once)</strong>
            <button type="button" onClick={() => setProvisionedCreds(null)} style={{ background: 'transparent', border: 'none', color: '#f0ceb3', cursor: 'pointer' }}><X size={16} /></button>
          </div>
          <div style={{ fontSize: '0.84rem', color: '#fff', lineHeight: '1.6' }}>
            Tenant ID: <code>{provisionedCreds.tenant_id}</code> | Username: <code>{provisionedCreds.username}</code> | Email: <code>{provisionedCreds.email}</code> | Temporary Password: <code>{provisionedCreds.temporary_password}</code>
          </div>
        </div>
      )}

      {error && (
        <div style={{ padding: '12px 16px', borderRadius: '8px', background: 'rgba(239,68,68,0.15)', border: '1px solid rgba(239,68,68,0.4)', color: '#fca5a5', marginBottom: '1rem', fontSize: '0.88rem' }}>
          {error}
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(330px, 1fr))', gap: '1.25rem' }}>
        {tenants.map((t) => {
          const isCurrentView = activeSlug === t.slug;
          const isActiveStatus = t.status === 'active';
          return (
            <div
              key={t.id || t.slug}
              className="glass-panel"
              style={{
                padding: '1.35rem',
                borderRadius: '14px',
                border: isCurrentView ? '1.5px solid var(--color-primary)' : '1px solid rgba(241,163,42,0.2)',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                gap: '1rem',
              }}
            >
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '8px', marginBottom: '0.75rem' }}>
                  <div>
                    <h3 style={{ margin: '0 0 3px 0', color: '#fff', fontSize: '1.1rem', fontWeight: 700 }}>{t.name}</h3>
                    <div style={{ fontSize: '0.8rem', color: 'var(--color-primary)', fontFamily: 'monospace' }}>
                      slug: {t.slug} {t.is_root ? '(Root Platform)' : ''}
                    </div>
                  </div>

                  <span
                    style={{
                      fontSize: '0.72rem',
                      fontWeight: 700,
                      padding: '3px 9px',
                      borderRadius: '12px',
                      textTransform: 'uppercase',
                      background: isActiveStatus ? 'rgba(16,185,129,0.16)' : 'rgba(239,68,68,0.18)',
                      color: isActiveStatus ? '#34d399' : '#fca5a5',
                      border: `1px solid ${isActiveStatus ? 'rgba(16,185,129,0.4)' : 'rgba(239,68,68,0.4)'}`,
                    }}
                  >
                    {t.status}
                  </span>
                </div>

                <div style={{ fontSize: '0.82rem', color: '#cbd5e1', marginBottom: '0.85rem' }}>
                  Contact: {t.contact_email || '-'} | Plan: <strong style={{ color: '#f0ceb3', textTransform: 'uppercase' }}>{t.plan}</strong>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '6px', background: 'rgba(0,0,0,0.28)', borderRadius: '8px', padding: '0.65rem', textAlign: 'center' }}>
                  <div>
                    <div style={{ fontSize: '1rem', fontWeight: 800, color: '#fff' }}>{t.students_count ?? 0}</div>
                    <div style={{ fontSize: '0.68rem', color: '#94a3b8' }}>Students</div>
                  </div>
                  <div>
                    <div style={{ fontSize: '1rem', fontWeight: 800, color: '#fff' }}>{t.instructors_count ?? 0}</div>
                    <div style={{ fontSize: '0.68rem', color: '#94a3b8' }}>Faculty</div>
                  </div>
                  <div>
                    <div style={{ fontSize: '1rem', fontWeight: 800, color: '#fff' }}>{t.admissions_count ?? 0}</div>
                    <div style={{ fontSize: '0.68rem', color: '#94a3b8' }}>Admissions</div>
                  </div>
                  <div>
                    <div style={{ fontSize: '1rem', fontWeight: 800, color: '#fff' }}>{t.admins_count ?? 0}</div>
                    <div style={{ fontSize: '0.68rem', color: '#94a3b8' }}>Admins</div>
                  </div>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '8px', borderTop: '1px solid rgba(255,255,255,0.08)', paddingTop: '0.85rem' }}>
                <button
                  type="button"
                  onClick={() => handleSwitchWorkspace(t.slug)}
                  disabled={isCurrentView}
                  style={{
                    flex: 1.4,
                    padding: '7px 12px',
                    borderRadius: '6px',
                    fontSize: '0.82rem',
                    fontWeight: 700,
                    cursor: isCurrentView ? 'default' : 'pointer',
                    background: isCurrentView ? 'var(--color-primary)' : 'rgba(241,163,42,0.14)',
                    color: isCurrentView ? '#1a0008' : 'var(--color-primary)',
                    border: '1px solid rgba(241,163,42,0.35)',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '4px',
                  }}
                >
                  <span>{isCurrentView ? 'Active Workspace' : 'Inspect Workspace'}</span>
                  {!isCurrentView && <ArrowRight size={13} />}
                </button>

                {!t.is_root && (
                  <button
                    type="button"
                    onClick={() => handleToggleStatus(t)}
                    style={{
                      flex: 1,
                      padding: '7px 12px',
                      borderRadius: '6px',
                      fontSize: '0.82rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      background: isActiveStatus ? 'rgba(239,68,68,0.12)' : 'rgba(16,185,129,0.14)',
                      color: isActiveStatus ? '#fca5a5' : '#34d399',
                      border: `1px solid ${isActiveStatus ? 'rgba(239,68,68,0.4)' : 'rgba(16,185,129,0.4)'}`,
                    }}
                  >
                    {isActiveStatus ? 'Suspend' : 'Activate'}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Provision Tenant Modal */}
      {showCreateModal && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 2000, display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'rgba(0,0,0,0.85)', backdropFilter: 'blur(8px)', padding: '1rem' }}>
          <div className="admin-modal-card" style={{ width: '100%', maxWidth: '520px', borderRadius: '20px', border: '1px solid rgba(241,163,42,0.35)', background: 'linear-gradient(135deg, rgba(105,14,31,0.98), rgba(44,5,13,0.99))', padding: '2rem', position: 'relative', maxHeight: '90vh', overflowY: 'auto' }}>
            <button type="button" onClick={() => setShowCreateModal(false)} style={{ position: 'absolute', top: '1rem', right: '1rem', background: 'rgba(255,255,255,0.1)', border: 'none', borderRadius: '50%', width: '32px', height: '32px', color: '#fff', cursor: 'pointer' }}><X size={16} /></button>
            <h3 style={{ color: '#fff', marginTop: 0, marginBottom: '0.4rem' }}>Provision New Academy Workspace</h3>
            <p style={{ color: '#f0ceb3', fontSize: '0.86rem', marginBottom: '1.25rem' }}>
              Creates an isolated tenant partition and automatically provisions its Tenant Admin account.
            </p>

            <form onSubmit={handleCreateTenant} style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
              <div>
                <label style={{ display: 'block', color: '#f0ceb3', fontSize: '0.82rem', fontWeight: 600, marginBottom: '4px' }}>Academy Name *</label>
                <input type="text" required value={form.name} onChange={(e) => handleNameChange(e.target.value)} placeholder="e.g. Al-Noor Arabic Institute" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(241,163,42,0.28)', color: '#fff', boxSizing: 'border-box' }} />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ display: 'block', color: '#f0ceb3', fontSize: '0.82rem', fontWeight: 600, marginBottom: '4px' }}>Tenant Slug *</label>
                  <input type="text" required value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} placeholder="al-noor" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(241,163,42,0.28)', color: '#fff', boxSizing: 'border-box', fontFamily: 'monospace' }} />
                </div>
                <div>
                  <label style={{ display: 'block', color: '#f0ceb3', fontSize: '0.82rem', fontWeight: 600, marginBottom: '4px' }}>Plan</label>
                  <select value={form.plan} onChange={(e) => setForm({ ...form, plan: e.target.value })} style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', background: '#2c050d', border: '1px solid rgba(241,163,42,0.28)', color: '#fff', boxSizing: 'border-box' }}>
                    <option value="starter">Starter</option>
                    <option value="standard">Standard</option>
                    <option value="enterprise">Enterprise</option>
                  </select>
                </div>
              </div>

              <div>
                <label style={{ display: 'block', color: '#f0ceb3', fontSize: '0.82rem', fontWeight: 600, marginBottom: '4px' }}>Official Admin Contact Email *</label>
                <input type="email" required value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} placeholder="admin@alnoor.edu" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(241,163,42,0.28)', color: '#fff', boxSizing: 'border-box' }} />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ display: 'block', color: '#f0ceb3', fontSize: '0.82rem', fontWeight: 600, marginBottom: '4px' }}>Max Students</label>
                  <input type="number" min={10} value={form.max_students} onChange={(e) => setForm({ ...form, max_students: e.target.value })} style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(241,163,42,0.28)', color: '#fff', boxSizing: 'border-box' }} />
                </div>
                <div>
                  <label style={{ display: 'block', color: '#f0ceb3', fontSize: '0.82rem', fontWeight: 600, marginBottom: '4px' }}>Max Instructors</label>
                  <input type="number" min={1} value={form.max_instructors} onChange={(e) => setForm({ ...form, max_instructors: e.target.value })} style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(241,163,42,0.28)', color: '#fff', boxSizing: 'border-box' }} />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ display: 'block', color: '#f0ceb3', fontSize: '0.82rem', fontWeight: 600, marginBottom: '4px' }}>Admin Username (Optional)</label>
                  <input type="text" value={form.admin_username} onChange={(e) => setForm({ ...form, admin_username: e.target.value })} placeholder="Auto: admin_<slug>" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(241,163,42,0.28)', color: '#fff', boxSizing: 'border-box' }} />
                </div>
                <div>
                  <label style={{ display: 'block', color: '#f0ceb3', fontSize: '0.82rem', fontWeight: 600, marginBottom: '4px' }}>Temp Password (Optional)</label>
                  <input type="text" value={form.admin_password} onChange={(e) => setForm({ ...form, admin_password: e.target.value })} placeholder="Auto-generated" style={{ width: '100%', padding: '10px 12px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(241,163,42,0.28)', color: '#fff', boxSizing: 'border-box' }} />
                </div>
              </div>

              <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem' }}>
                <button type="button" onClick={() => setShowCreateModal(false)} style={{ flex: 1, padding: '11px', borderRadius: '10px', background: 'rgba(255,255,255,0.08)', border: '1px solid rgba(255,255,255,0.15)', color: '#fff', cursor: 'pointer', fontWeight: 600 }}>Cancel</button>
                <button type="submit" disabled={submitting} className="btn-primary" style={{ flex: 1.5, padding: '11px', borderRadius: '10px', fontWeight: 700, cursor: submitting ? 'not-allowed' : 'pointer', opacity: submitting ? 0.7 : 1 }}>
                  {submitting ? 'Provisioning...' : 'Provision Workspace'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
