import React from 'react';
import { Megaphone, CheckCircle2, Send } from 'lucide-react';
import { inputStyle } from '../common/styles';

export function AnnouncementsTab({
  bcSuccess,
  bcError,
  bcTargetRole,
  setBcTargetRole,
  bcTargetUser,
  setBcTargetUser,
  bcTitle,
  setBcTitle,
  bcMessage,
  setBcMessage,
  bcSending,
  handleBroadcastSubmit,
  students,
  instructors,
}) {
  return (
    <div>
      <div style={{ marginBottom: '1.5rem' }}>
        <h2 style={{ color: 'var(--color-white)', margin: 0, fontSize: '1.6rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Megaphone size={24} style={{ color: 'var(--color-primary)' }} /> Broadcast Announcements &amp; Notifications
        </h2>
        <p style={{ color: '#f0ceb3', fontSize: '0.9rem', marginTop: '4px' }}>
          Dispatch custom alert messages to Students, Instructors, All Platform Users, or Specific Individuals.
        </p>
      </div>

      {bcSuccess && (
        <div style={{ background: 'rgba(46, 204, 113, 0.15)', border: '1px solid rgba(46, 204, 113, 0.4)', color: '#2ecc71', padding: '12px 16px', borderRadius: '8px', marginBottom: '1.2rem', display: 'flex', alignItems: 'center', gap: '8px' }}>
          <CheckCircle2 size={18} /> {bcSuccess}
        </div>
      )}

      {bcError && (
        <div style={{ background: 'rgba(231, 76, 60, 0.15)', border: '1px solid rgba(231, 76, 60, 0.4)', color: '#e74c3c', padding: '12px 16px', borderRadius: '8px', marginBottom: '1.2rem' }}>
          {bcError}
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.5rem' }}>
        {/* Broadcast Form Panel */}
        <div className="glass-panel" style={{ padding: '1.8rem', borderRadius: '12px' }}>
          <h3 style={{ color: '#fff', fontSize: '1.1rem', marginBottom: '1.2rem', fontWeight: 'bold' }}>Compose Broadcast</h3>

          <form onSubmit={handleBroadcastSubmit}>
            <div style={{ marginBottom: '1rem' }}>
              <label htmlFor="admin_bc_target_role" style={{ display: 'block', color: '#f0ceb3', fontSize: '0.85rem', marginBottom: '6px' }}>Target Audience</label>
              <select
                id="admin_bc_target_role"
                value={bcTargetRole}
                onChange={(e) => setBcTargetRole(e.target.value)}
                style={{ ...inputStyle, width: '100%', background: 'rgba(255,255,255,0.05)', color: '#fff' }}
              >
                <option value="all" style={{ background: '#2c050d' }}>All Platform Users (Students + Instructors)</option>
                <option value="student" style={{ background: '#2c050d' }}>All Enrolled Students Only</option>
                <option value="instructor" style={{ background: '#2c050d' }}>All Instructors Only</option>
                <option value="specific" style={{ background: '#2c050d' }}>Specific User (By ID / Name)</option>
              </select>
            </div>

            {bcTargetRole === 'specific' && (
              <div style={{ marginBottom: '1rem' }}>
                <label htmlFor="admin_bc_target_user" style={{ display: 'block', color: '#f0ceb3', fontSize: '0.85rem', marginBottom: '6px' }}>Select Specific Recipient</label>
                <select
                  id="admin_bc_target_user"
                  value={bcTargetUser}
                  onChange={(e) => setBcTargetUser(e.target.value)}
                  style={{ ...inputStyle, width: '100%', background: 'rgba(255,255,255,0.05)', color: '#fff' }}
                >
                  <option value="" style={{ background: '#2c050d' }}>-- Select Recipient --</option>
                  <optgroup label="Students" style={{ background: '#2c050d' }}>
                    {students.map(s => (
                      <option key={s._id || s.id} value={s._id || s.id} style={{ background: '#2c050d' }}>
                        {s.full_name || s.student_name || s.username} ({s.roll_number || 'Student'})
                      </option>
                    ))}
                  </optgroup>
                  <optgroup label="Instructors" style={{ background: '#2c050d' }}>
                    {instructors.map(inst => (
                      <option key={inst._id || inst.id} value={inst._id || inst.id} style={{ background: '#2c050d' }}>
                        {inst.full_name || inst.name || inst.username} ({inst.specialization || 'Instructor'})
                      </option>
                    ))}
                  </optgroup>
                </select>
              </div>
            )}

            <div style={{ marginBottom: '1rem' }}>
              <label htmlFor="admin_bc_title" style={{ display: 'block', color: '#f0ceb3', fontSize: '0.85rem', marginBottom: '6px' }}>Announcement Title</label>
              <input
                id="admin_bc_title"
                type="text"
                placeholder="e.g. Important Platform Maintenance / Class Reschedule"
                value={bcTitle}
                onChange={(e) => setBcTitle(e.target.value)}
                required
                style={{ ...inputStyle, width: '100%' }}
              />
            </div>

            <div style={{ marginBottom: '1.2rem' }}>
              <label htmlFor="admin_bc_message" style={{ display: 'block', color: '#f0ceb3', fontSize: '0.85rem', marginBottom: '6px' }}>Message Content</label>
              <textarea
                id="admin_bc_message"
                rows={4}
                placeholder="Type your detailed message here..."
                value={bcMessage}
                onChange={(e) => setBcMessage(e.target.value)}
                required
                style={{ ...inputStyle, width: '100%', resize: 'vertical' }}
              />
            </div>

            <button
              type="submit"
              disabled={bcSending}
              className="btn-primary"
              style={{ width: '100%', padding: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', cursor: bcSending ? 'wait' : 'pointer' }}
            >
              <Send size={16} /> {bcSending ? 'Broadcasting...' : 'Send Announcement'}
            </button>
          </form>
        </div>

        {/* Live Preview Card */}
        <div className="glass-panel admin-broadcast-panel" style={{ padding: '1.8rem', borderRadius: '12px' }}>
          <h3 className="admin-broadcast-panel-title" style={{ fontSize: '1.1rem', marginBottom: '1.2rem', fontWeight: 'bold' }}>Recipient Notification Preview</h3>
          <p className="admin-broadcast-panel-sub" style={{ fontSize: '0.82rem', marginBottom: '1rem' }}>
            Here is how this announcement will render in recipient notification lists:
          </p>

          <div className="admin-broadcast-preview-box" style={{ borderRadius: '10px', padding: '1.2rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
              <span className="admin-broadcast-badge" style={{ fontSize: '0.75rem', fontWeight: 'bold', padding: '2px 8px', borderRadius: '4px' }}>
                ADMIN ANNOUNCEMENT
              </span>
              <span className="admin-broadcast-time" style={{ fontSize: '0.75rem' }}>Just now</span>
            </div>
            <h4 className="admin-broadcast-preview-title" style={{ fontSize: '1rem', margin: '6px 0', fontWeight: 'bold' }}>
              {bcTitle || 'Sample Announcement Title'}
            </h4>
            <p className="admin-broadcast-preview-msg" style={{ fontSize: '0.88rem', margin: 0, whiteSpace: 'pre-wrap' }}>
              {bcMessage || 'Sample announcement text will be displayed here for the selected target audience.'}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
