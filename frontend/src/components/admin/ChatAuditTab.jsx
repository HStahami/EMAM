import React from 'react';
import { Shield, RefreshCw, MessageSquare } from 'lucide-react';
import { inputStyle } from '../common/styles';

export function ChatAuditTab({
  fetchAuditThreads,
  loadingAuditThreads,
  auditThreads,
  auditActiveThread,
  handleSelectAuditThread,
  loadingAuditHistory,
  auditMessages,
}) {
  return (
    <div>
      <div style={{ marginBottom: '1.5rem' }}>
        <h2 style={{ color: 'var(--color-white)', margin: 0, fontSize: '1.6rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Shield size={24} style={{ color: 'var(--color-primary)' }} /> Student-Instructor Communication Audit
        </h2>
        <p style={{ color: '#f0ceb3', fontSize: '0.9rem', marginTop: '4px' }}>
          Read-only administrative monitoring of all private direct messaging threads across the platform.
        </p>
      </div>

      {/* Security Banner */}
      <div style={{ background: 'rgba(241, 163, 42, 0.15)', border: '1px solid rgba(241, 163, 42, 0.15)', padding: '12px 18px', borderRadius: '8px', marginBottom: '1.5rem', color: '#f1a32a', fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: '10px' }}>
        <Shield size={18} style={{ flexShrink: 0 }} />
        <span>
          <strong> Audit Oversight Active:</strong> Administrators can inspect conversation history between students and their assigned instructors for policy compliance. Sending messages into private user threads is restricted.
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(280px, 340px) 1fr', gap: '1.5rem', minHeight: '520px' }}>
        {/* Threads Sidebar */}
        <div className="glass-panel" style={{ padding: '1.2rem', borderRadius: '12px', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <h3 style={{ color: '#fff', fontSize: '1.05rem', margin: 0, fontWeight: 'bold' }}>Active Threads</h3>
            <button type="button" onClick={() => { void fetchAuditThreads(); }} className="btn-secondary" style={{ padding: '4px 8px', fontSize: '0.78rem', display: 'flex', alignItems: 'center', gap: '4px' }}>
              <RefreshCw size={12} /> Refresh
            </button>
          </div>

          {loadingAuditThreads ? (
            <div style={{ color: '#aaa', padding: '2rem', textAlign: 'center', fontSize: '0.9rem' }}>Loading threads...</div>
          ) : auditThreads.length === 0 ? (
            <div style={{ color: '#888', padding: '2rem', textAlign: 'center', fontSize: '0.88rem' }}>No student-instructor threads found yet.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', overflowY: 'auto', maxHeight: '480px' }} className="no-scrollbar">
              {auditThreads.map((th) => {
                const thId = th.thread_id || th._id || th.id;
                const activeId = auditActiveThread ? (auditActiveThread.thread_id || auditActiveThread._id || auditActiveThread.id) : null;
                const isSelected = activeId && activeId === thId;
                return (
                  <button
                    type="button"
                    key={thId}
                    onClick={() => handleSelectAuditThread(th)}
                    style={{
                      width: '100%',
                      textAlign: 'left',
                      padding: '12px',
                      borderRadius: '8px',
                      background: isSelected ? 'rgba(241, 163, 42, 0.15)' : 'rgba(255, 255, 255, 0.03)',
                      border: isSelected ? '1px solid rgba(241, 163, 42, 0.15)' : '1px solid rgba(255, 255, 255, 0.06)',
                      cursor: 'pointer',
                      transition: 'all 0.2s ease',
                      fontFamily: 'inherit',
                      fontSize: 'inherit'
                    }}
                  >
                    <div style={{ color: '#fff', fontWeight: 'bold', fontSize: '0.9rem', marginBottom: '4px' }}>
                      {th.student_name || 'Student'} - {th.instructor_name || 'Instructor'}
                    </div>
                    <div style={{ color: '#aaa', fontSize: '0.78rem', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {th.last_message || 'No messages exchanged yet'}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Messages Viewer Area */}
        <div className="glass-panel" style={{ padding: '1.2rem', borderRadius: '12px', display: 'flex', flexDirection: 'column' }}>
          {auditActiveThread ? (
            <>
              <div style={{ paddingBottom: '1rem', borderBottom: '1px solid rgba(255,255,255,0.1)', marginBottom: '1rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <h3 style={{ color: '#fff', fontSize: '1.1rem', margin: 0, fontWeight: 'bold' }}>
                    Chat Audit: {auditActiveThread.student_name} &amp; {auditActiveThread.instructor_name}
                  </h3>
                  <span style={{ fontSize: '0.75rem', color: '#f1a32a' }}>
                    Thread ID: {auditActiveThread.thread_id || auditActiveThread._id || auditActiveThread.id}
                  </span>
                </div>
                <span style={{ fontSize: '0.75rem', padding: '4px 10px', borderRadius: '6px', background: 'rgba(255,255,255,0.06)', color: '#aaa', border: '1px solid rgba(255,255,255,0.1)' }}>
                  Read-Only Audit Mode
                </span>
              </div>

              {/* Message Stream */}
              <div style={{ flex: 1, overflowY: 'auto', maxHeight: '360px', paddingRight: '6px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {loadingAuditHistory ? (
                  <div style={{ color: '#aaa', textAlign: 'center', padding: '2rem' }}>Loading message log...</div>
                ) : auditMessages.length === 0 ? (
                  <div style={{ color: '#888', textAlign: 'center', padding: '2rem' }}>No messages in this chat thread yet.</div>
                ) : (
                  auditMessages.map((msg) => {
                    const senderDisplay = msg.sender_name || (msg.sender_role === 'student' ? auditActiveThread.student_name : auditActiveThread.instructor_name);
                    return (
                      <div key={msg._id || msg.id} style={{ display: 'flex', flexDirection: 'column', alignItems: msg.sender_role === 'student' ? 'flex-start' : 'flex-end' }}>
                        <div style={{ fontSize: '0.72rem', color: '#888', marginBottom: '3px' }}>
                          <strong style={{ color: msg.sender_role === 'student' ? '#f0ceb3' : 'var(--color-primary)' }}>
                            {senderDisplay} ({msg.sender_role})
                          </strong> • {new Date(msg.timestamp || msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </div>
                        <div style={{
                          maxWidth: '75%',
                          padding: '10px 14px',
                          borderRadius: '12px',
                          background: msg.sender_role === 'student' ? 'rgba(105, 14, 31, 0.55)' : 'rgba(241, 163, 42, 0.15)',
                          border: msg.sender_role === 'student' ? '1px solid rgba(241, 163, 42, 0.25)' : '1px solid rgba(241, 163, 42, 0.35)',
                          color: '#fff',
                          fontSize: '0.88rem',
                          lineHeight: '1.4'
                        }}>
                          {msg.content}
                        </div>
                      </div>
                    );
                  })
                )}
              </div>

              {/* Locked Bottom Message Input Bar */}
              <div style={{ marginTop: 'auto', paddingTop: '1rem', borderTop: '1px solid rgba(255,255,255,0.1)', display: 'flex', alignItems: 'center', gap: '10px' }}>
                <input
                  type="text"
                  disabled
                  placeholder="Message input disabled for admin monitoring session..."
                  style={{ ...inputStyle, width: '100%', opacity: 0.5, cursor: 'not-allowed' }}
                />
                <button type="button" disabled className="btn-secondary" style={{ opacity: 0.5, cursor: 'not-allowed', padding: '10px 16px' }}>
                  Locked
                </button>
              </div>
            </>
          ) : (
            <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: '#888' }}>
              <MessageSquare size={48} style={{ opacity: 0.3, marginBottom: '1rem' }} />
              <p>Select a student-instructor thread from the sidebar to audit conversation history.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
