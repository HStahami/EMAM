import React from 'react';
import { Bell, CheckCircle2 } from 'lucide-react';
import { API_BASE } from '../../api/client';

export function NotificationsTab({
  notifications,
  unreadNotifsCount,
  handleMarkAllNotifsRead,
  handleMarkSingleNotifRead,
  setActiveTab,
  setClassViewMode,
  setRescheduleFilter,
  fetchReschedules,
  students,
  setStudents,
  setViewingStudent,
  headers,
}) {
  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ color: 'var(--color-white)', margin: 0, fontSize: '1.6rem' }}>Live System Alerts & Notifications</h2>
          <p style={{ color: '#aaa', margin: '4px 0 0 0', fontSize: '0.9rem' }}>
            Real-time notifications for student profile completions, registrations, and updates.
          </p>
        </div>
        {unreadNotifsCount > 0 && (
          <button
            type="button"
            onClick={handleMarkAllNotifsRead}
            className="glass-panel"
            style={{ padding: '8px 16px', color: 'var(--color-primary)', borderColor: 'var(--color-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.9rem', cursor: 'pointer' }}
          >
            <CheckCircle2 size={16} /> Mark All as Read
          </button>
        )}
      </div>

      {notifications.length === 0 ? (
        <div className="glass-panel" style={{ padding: '3.5rem 2rem', textAlign: 'center', color: '#888' }}>
          <Bell size={44} style={{ margin: '0 auto 1rem auto', opacity: 0.35, color: 'var(--color-primary)' }} />
          <p style={{ fontSize: '1.15rem', color: '#e0e0e0', margin: 0, fontWeight: '500' }}>No notifications yet</p>
          <p style={{ fontSize: '0.88rem', marginTop: '0.5rem', color: '#888' }}>
            When a student completes their profile or registers, instant alerts will appear here.
          </p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {notifications.map((notif) => {
            const isUnread = !notif.is_read;
            const isProfileCompleted = notif.notification_type === 'student_profile_completed';
            return (
              <div
                key={notif._id || notif.id}
                className="glass-panel"
                style={{
                  padding: '1.25rem 1.5rem',
                  borderLeft: isUnread ? '4px solid var(--color-primary)' : '4px solid rgba(255,255,255,0.1)',
                  background: isUnread ? 'rgba(241, 163, 42, 0.15)' : 'rgba(255, 255, 255, 0.03)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'flex-start',
                  gap: '1rem',
                  flexWrap: 'wrap',
                  transition: 'all 0.2s ease'
                }}
              >
                <div style={{ flex: 1, minWidth: '240px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.35rem' }}>
                    <span style={{
                      fontSize: '0.75rem',
                      fontWeight: '600',
                      textTransform: 'uppercase',
                      padding: '2px 8px',
                      borderRadius: '4px',
                      background: notif.notification_type === 'student_update_request' ? 'rgba(243, 156, 18, 0.25)' : (isUnread ? 'rgba(241, 163, 42, 0.15)' : 'rgba(255,255,255,0.1)'),
                      color: notif.notification_type === 'student_update_request' ? '#f39c12' : (isUnread ? 'var(--color-primary)' : '#aaa')
                    }}>
                      {notif.notification_type === 'student_update_request' ? 'Update Request' : isProfileCompleted ? 'Profile Completed' : (notif.notification_type || 'Alert')}
                    </span>
                    <span style={{ fontSize: '0.8rem', color: '#777' }}>
                      {notif.created_at ? new Date(notif.created_at).toLocaleString() : ''}
                    </span>
                    {isUnread && (
                      <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: 'var(--color-primary)' }} title="Unread" />
                    )}
                  </div>
                  <h4 style={{ color: 'var(--color-white)', margin: '0 0 0.4rem 0', fontSize: '1.05rem', fontWeight: '600' }}>
                    {notif.title}
                  </h4>
                  <p style={{ color: '#ccc', margin: 0, fontSize: '0.92rem', lineHeight: '1.4' }}>
                    {notif.message}
                  </p>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                  {(notif.type === 'reschedule' || notif.notification_type === 'reschedule') && (
                    <button
                      type="button"
                      onClick={() => {
                        setActiveTab('classes');
                        setClassViewMode('reschedules');
                        setRescheduleFilter('all');
                        void fetchReschedules('all');
                      }}
                      className="btn-primary"
                      style={{ padding: '6px 14px', fontSize: '0.82rem', fontWeight: 600, cursor: 'pointer', whiteSpace: 'nowrap' }}
                    >
                      Review Request
                    </button>
                  )}
                  {(isProfileCompleted || notif.notification_type === 'student_update_request') && (
                    <button
                      type="button"
                      onClick={async () => {
                        setActiveTab('students');
                        if (notif.related_entity_id) {
                          let found = students.find(s => String(s._id || s.id) === String(notif.related_entity_id));
                          if (!found) {
                            try {
                              const res = await fetch(`${API_BASE}/students/`, { headers });
                              const data = await res.json();
                              if (Array.isArray(data)) {
                                setStudents(data);
                                found = data.find(s => String(s._id || s.id) === String(notif.related_entity_id));
                              }
                            } catch (e) { console.error(e); }
                          }
                          if (found) setViewingStudent(found);
                        }
                      }}
                      className="glass-panel"
                      style={{ padding: '6px 12px', fontSize: '0.85rem', color: notif.notification_type === 'student_update_request' ? '#f39c12' : 'var(--color-primary)', borderColor: notif.notification_type === 'student_update_request' ? '#f39c12' : 'var(--color-primary)', cursor: 'pointer' }}
                    >
                      View Student Profile
                    </button>
                  )}
                  {isUnread && (
                    <button
                      type="button"
                      onClick={() => handleMarkSingleNotifRead(notif._id || notif.id)}
                      className="glass-panel"
                      style={{ padding: '6px 12px', fontSize: '0.85rem', color: '#aaa', cursor: 'pointer' }}
                      title="Mark as read"
                    >
                      Mark Read
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
