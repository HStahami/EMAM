import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, Keyboard, Award, TrendingUp, CalendarCheck, CheckSquare, ArrowRight } from 'lucide-react';
import { studentsApi } from '../../api';
import { useAuth } from '../../context/AuthContext';

export function StudentDashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    void loadDashboard(true);
    const interval = setInterval(() => { void loadDashboard(false); }, 8000);
    return () => clearInterval(interval);
  }, []);

  const loadDashboard = async (isFirst = true) => {
    try {
      if (isFirst) setLoading(true);
      setError(null);
      const summary = await studentsApi.getDashboardSummary();
      setData(summary);
    } catch (err) {
      console.error('Error loading student dashboard:', err);
      if (isFirst) setError('Failed to load dashboard data. Please refresh.');
    } finally {
      if (isFirst) setLoading(false);
    }
  };

  if (loading) {
    return (
      <div style={{ textAlign: 'center', padding: '4rem 1rem', color: 'rgba(241,163,42,0.55)' }}>
        <p style={{ fontSize: '1.1rem', color: 'var(--color-primary)' }}>Loading your learning dashboard...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="glass-panel" style={{ padding: '2rem', textAlign: 'center', color: '#f87171' }}>
        <p>{error}</p>
        <button onClick={loadDashboard} className="btn-primary" style={{ border: 'none', cursor: 'pointer', marginTop: '1rem' }}>
          Try Again
        </button>
      </div>
    );
  }

  const progress = data?.progress || {};
  const course = data?.course;
  const instructor = data?.instructor;
  const slot = data?.slot;
  const upcomingTasks = data?.upcoming_tasks || [];
  const recentSubmissions = data?.recent_submissions || [];
  const attendanceRate = progress?.attendance?.attendance_rate ?? 100;
  const overallProgress = progress?.overall_progress_score ?? 0;
  const avgScore = progress?.assessments?.average_score;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      {/* Welcome & Class Header Banner */}
      <div
        className="glass-panel"
        style={{
          padding: '2rem',
          background: 'linear-gradient(135deg, rgba(44, 5, 13, 0.65) 0%, rgba(44, 5, 13, 0.85) 100%)',
          borderLeft: '4px solid var(--color-primary)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1.5rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', background: 'rgba(241, 163, 42, 0.12)', color: 'var(--color-primary)', padding: '2px 8px', borderRadius: '4px', fontWeight: 600 }}>
              {data?.student?.student_code || 'STUDENT'}
            </span>
            <span style={{ fontSize: '0.8rem', background: 'rgba(241, 163, 42, 0.15)', color: 'var(--color-primary)', padding: '2px 8px', borderRadius: '4px', fontWeight: 600 }}>
              Active Enrolled
            </span>
          </div>

          <h1 style={{ fontSize: '1.8rem', fontWeight: 700, color: '#fff', margin: '0 0 0.4rem 0' }}>
            Ahlan wa Sahlan, {data?.student?.name || user?.username}!
          </h1>

          <p style={{ color: '#f0ceb3', fontSize: '0.95rem', margin: 0, maxWidth: '600px', lineHeight: '1.45' }}>
            Welcome to your Emam learning portal. Track assignments, attend live sessions, and view your academic achievements.
          </p>

          <button
            type="button"
            onClick={() => window.dispatchEvent(new CustomEvent('open-emam-feature-tour'))}
            style={{
              marginTop: '0.9rem',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '0.45rem 1rem',
              borderRadius: '6px',
              backgroundColor: 'rgba(241, 163, 42, 0.12)',
              border: '1px solid rgba(241, 163, 42, 0.35)',
              color: 'var(--color-primary)',
              fontSize: '0.82rem',
              fontWeight: 600,
              cursor: 'pointer',
              transition: 'all 0.15s ease',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.backgroundColor = 'rgba(241, 163, 42, 0.22)';
              e.currentTarget.style.transform = 'translateY(-1px)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.backgroundColor = 'rgba(241, 163, 42, 0.12)';
              e.currentTarget.style.transform = 'none';
            }}
          >
            Take Feature Tour
          </button>
        </div>

        {/* Course & Slot Summary Badge */}
        {slot && (
          <div
            style={{
              padding: '1rem 1.25rem',
              backgroundColor: 'rgba(255, 255, 255, 0.05)',
              borderRadius: '8px',
              border: '1px solid rgba(241, 163, 42, 0.18)',
              minWidth: '220px',
            }}
          >
            <div style={{ fontSize: '0.75rem', color: 'rgba(241,163,42,0.55)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              Your Class Timetable
            </div>
            <div style={{ fontSize: '1rem', fontWeight: 700, color: '#fff', marginTop: '0.25rem' }}>
              {slot.days} {slot.time ? `— ${slot.time}` : ''}
            </div>
            {instructor && (
              <div style={{ fontSize: '0.8rem', color: 'var(--color-primary)', marginTop: '0.2rem' }}>
                Instructor: {instructor.name}
              </div>
            )}
            <div style={{ marginTop: '0.75rem' }}>
              {slot.is_live ? (
                <Link
                  to="/student/classroom"
                  className="btn-primary"
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '8px',
                    padding: '9px 14px',
                    fontSize: '0.85rem',
                    textDecoration: 'none',
                    fontWeight: 700,
                    borderRadius: '6px',
                    backgroundColor: 'var(--color-primary)',
                    color: '#fff',
                    boxShadow: '0 0 12px rgba(241, 163, 42, 0.15)'
                  }}
                >
                  <span style={{ display: 'inline-block', width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#fff' }} />
                  Instructor is Live — Join Class
                </Link>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  <div style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '6px',
                    fontSize: '0.75rem',
                    color: '#f0ceb3',
                    backgroundColor: 'rgba(255, 255, 255, 0.06)',
                    padding: '5px 8px',
                    borderRadius: '4px',
                    border: '1px solid rgba(241, 163, 42, 0.18)'
                  }}>
                    <span>Class Not Started Yet</span>
                  </div>
                  <Link
                    to="/student/classroom"
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: '8px',
                      padding: '7px 12px',
                      fontSize: '0.82rem',
                      textDecoration: 'none',
                      fontWeight: 600,
                      borderRadius: '6px',
                      backgroundColor: 'rgba(241, 163, 42, 0.12)',
                      color: '#f0ceb3',
                      border: '1px solid rgba(241, 163, 42, 0.18)'
                    }}
                  >
                    <BookOpen size={15} /> Open Classroom & Notes
                  </Link>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Arabic Touch-Typing Lab Banner */}
      <div
        className="glass-panel"
        style={{
          padding: '1.5rem 2rem',
          background: 'linear-gradient(135deg, rgba(105, 14, 31, 0.6) 0%, rgba(44, 5, 13, 0.85) 100%)',
          border: '1px solid rgba(241, 163, 42, 0.28)',
          borderRadius: '12px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1.25rem'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
          <div
            style={{
              width: '52px',
              height: '52px',
              borderRadius: '12px',
              backgroundColor: 'rgba(241, 163, 42, 0.15)',
              border: '1px solid rgba(241, 163, 42, 0.15)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--color-primary)'
            }}
          >
            <Keyboard size={28} />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, padding: '2px 8px', borderRadius: '4px', backgroundColor: 'rgba(241, 163, 42, 0.12)', color: '#f0ceb3', border: '1px solid rgba(241, 163, 42, 0.25)' }}>
                200 Practice Levels
              </span>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, padding: '2px 8px', borderRadius: '4px', backgroundColor: 'rgba(241, 163, 42, 0.15)', color: 'var(--color-primary)', border: '1px solid rgba(241, 163, 42, 0.15)' }}>
                Verified Certificate
              </span>
            </div>
            <h3 style={{ fontSize: '1.25rem', fontWeight: 700, color: '#fff', margin: 0 }}>
              Arabic Touch-Typing Lab
            </h3>
            <p style={{ color: '#f0ceb3', fontSize: '0.85rem', margin: '0.25rem 0 0 0' }}>
              Master touch typing on the Arabic keyboard across 200 progressive levels to earn your official certificate.
            </p>
          </div>
        </div>

        <Link
          to="/student/typing-lab"
          className="btn-primary"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            padding: '0.75rem 1.5rem',
            fontSize: '0.9rem',
            fontWeight: 700,
            textDecoration: 'none',
            borderRadius: '8px',
            background: 'linear-gradient(135deg, #f1a32a, #d48b19)',
            color: 'rgba(44, 5, 13, 0.85)',
            boxShadow: '0 4px 14px rgba(241, 163, 42, 0.15)'
          }}
        >
          <Keyboard size={18} />
          <span>Enter Typing Lab</span>
        </Link>
      </div>

      {/* KPI Metrics Cards */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '1.25rem',
        }}
      >
        <Link
          to="/student/reports"
          className="glass-panel portal-stat-card"
          style={{
            padding: '1.35rem',
            borderLeft: '4px solid #8b152b',
            textDecoration: 'none',
            color: 'inherit',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            gap: '0.7rem',
          }}
        >
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'rgba(241,163,42,0.55)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                Overall Progress
              </span>
              <div className="portal-stat-card-icon" style={{ width: 34, height: 34, borderRadius: 9, background: 'rgba(139, 21, 43, 0.14)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <TrendingUp size={18} color="var(--color-primary)" />
              </div>
            </div>
            <div style={{ fontSize: '1.85rem', fontWeight: 800, color: '#fff', margin: '0.35rem 0' }}>
              {overallProgress}%
            </div>
            <div style={{ height: '6px', backgroundColor: 'rgba(255, 255, 255, 0.1)', borderRadius: '999px', overflow: 'hidden' }}>
              <div style={{ width: `${overallProgress}%`, height: '100%', background: 'linear-gradient(90deg, #690e1f 0%, #f1a32a 100%)' }} />
            </div>
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-primary)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            <span>View report</span>
            <ArrowRight size={13} className="portal-stat-card-arrow" />
          </div>
        </Link>

        <Link
          to="/student/courses"
          className="glass-panel portal-stat-card"
          style={{
            padding: '1.35rem',
            borderLeft: '4px solid #f1a32a',
            textDecoration: 'none',
            color: 'inherit',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            gap: '0.7rem',
          }}
        >
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'rgba(241,163,42,0.55)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                Course Classes
              </span>
              <div className="portal-stat-card-icon" style={{ width: 34, height: 34, borderRadius: 9, background: 'rgba(241, 163, 42, 0.14)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <BookOpen size={18} color="#f1a32a" />
              </div>
            </div>
            <div style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--color-primary)', margin: '0.35rem 0' }}>
              {progress?.classes?.completed_classes || 0} / {progress?.classes?.total_classes || 24}
            </div>
            <div style={{ height: '6px', backgroundColor: 'rgba(255, 255, 255, 0.1)', borderRadius: '999px', overflow: 'hidden', marginBottom: '0.4rem' }}>
              <div style={{ width: `${progress?.classes?.progress_percent || 0}%`, height: '100%', background: 'linear-gradient(90deg, #690e1f 0%, #f1a32a 100%)' }} />
            </div>
            <div style={{ fontSize: '0.75rem', color: 'rgba(241,163,42,0.75)' }}>
              {progress?.classes?.remaining_classes ?? (progress?.classes?.total_classes || 24)} classes remaining ({progress?.classes?.progress_percent || 0}%)
            </div>
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-primary)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            <span>View courses</span>
            <ArrowRight size={13} className="portal-stat-card-arrow" />
          </div>
        </Link>

        <Link
          to="/student/attendance"
          className="glass-panel portal-stat-card"
          style={{
            padding: '1.35rem',
            borderLeft: '4px solid #10b981',
            textDecoration: 'none',
            color: 'inherit',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            gap: '0.7rem',
          }}
        >
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'rgba(241,163,42,0.55)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                Attendance Rate
              </span>
              <div className="portal-stat-card-icon" style={{ width: 34, height: 34, borderRadius: 9, background: 'rgba(16, 185, 129, 0.14)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <CalendarCheck size={18} color="#10b981" />
              </div>
            </div>
            <div style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--color-primary)', margin: '0.35rem 0' }}>
              {attendanceRate}%
            </div>
            <div style={{ fontSize: '0.75rem', color: 'rgba(241,163,42,0.55)' }}>
              {progress?.attendance?.present || 0} sessions attended
            </div>
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-primary)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            <span>Attendance log</span>
            <ArrowRight size={13} className="portal-stat-card-arrow" />
          </div>
        </Link>

        <Link
          to="/student/tasks"
          className="glass-panel portal-stat-card"
          style={{
            padding: '1.35rem',
            borderLeft: '4px solid #6366f1',
            textDecoration: 'none',
            color: 'inherit',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            gap: '0.7rem',
          }}
        >
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'rgba(241,163,42,0.55)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                Tasks Completed
              </span>
              <div className="portal-stat-card-icon" style={{ width: 34, height: 34, borderRadius: 9, background: 'rgba(99, 102, 241, 0.14)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <CheckSquare size={18} color="#818cf8" />
              </div>
            </div>
            <div style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--color-primary)', margin: '0.35rem 0' }}>
              {progress?.tasks?.total_submitted || 0} / {progress?.tasks?.total_assigned || 0}
            </div>
            <div style={{ fontSize: '0.75rem', color: 'rgba(241,163,42,0.55)' }}>
              {progress?.tasks?.completion_rate || 0}% completion
            </div>
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-primary)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            <span>Open tasks</span>
            <ArrowRight size={13} className="portal-stat-card-arrow" />
          </div>
        </Link>

        <Link
          to="/student/submissions"
          className="glass-panel portal-stat-card"
          style={{
            padding: '1.35rem',
            borderLeft: '4px solid #d97706',
            textDecoration: 'none',
            color: 'inherit',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            gap: '0.7rem',
          }}
        >
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'rgba(241,163,42,0.55)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                Average Grade
              </span>
              <div className="portal-stat-card-icon" style={{ width: 34, height: 34, borderRadius: 9, background: 'rgba(217, 119, 6, 0.14)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Award size={18} color="#f59e0b" />
              </div>
            </div>
            <div style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--color-primary)', margin: '0.35rem 0' }}>
              {avgScore !== null && avgScore !== undefined ? `${avgScore}%` : 'N/A'}
            </div>
            <div style={{ fontSize: '0.75rem', color: 'rgba(241,163,42,0.55)' }}>
              {progress?.assessments?.total_graded || 0} graded tasks
            </div>
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--color-primary)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            <span>View grades</span>
            <ArrowRight size={13} className="portal-stat-card-arrow" />
          </div>
        </Link>
      </div>

      {/* Quick Actions Bar */}
      <div
        className="glass-panel"
        style={{
          padding: '1.25rem 1.5rem',
          display: 'flex',
          gap: '1rem',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <span style={{ fontSize: '0.9rem', fontWeight: 600, color: '#fff' }}>Quick LMS Actions:</span>
        <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
          <Link to="/student/tasks" className="btn-primary" style={{ textDecoration: 'none', padding: '0.55rem 1.2rem', fontSize: '0.85rem' }}>
            View Tasks
          </Link>
          <Link to="/student/courses" className="glass-panel" style={{ textDecoration: 'none', padding: '0.55rem 1.2rem', fontSize: '0.85rem', color: '#fff', border: '1px solid rgba(241, 163, 42, 0.18)' }}>
            Course Syllabus
          </Link>
          <Link to="/student/attendance" className="glass-panel" style={{ textDecoration: 'none', padding: '0.55rem 1.2rem', fontSize: '0.85rem', color: '#fff', border: '1px solid rgba(241, 163, 42, 0.18)' }}>
            Attendance Sheet
          </Link>
          <Link to="/student/resources" className="glass-panel" style={{ textDecoration: 'none', padding: '0.55rem 1.2rem', fontSize: '0.85rem', color: '#fff', border: '1px solid rgba(241, 163, 42, 0.18)' }}>
            Study Materials
          </Link>
        </div>
      </div>

      {/* Two Column Layout: Upcoming Tasks & Recent Grades */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '1.5rem' }}>
        {/* Upcoming Tasks */}
        <div className="glass-panel" style={{ padding: '1.5rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
            <h2 style={{ fontSize: '1.15rem', color: '#fff', margin: 0, fontWeight: 600 }}>
              Coursework & Assignments
            </h2>
            <Link to="/student/tasks" style={{ color: 'var(--color-primary)', fontSize: '0.8rem', textDecoration: 'none', fontWeight: 600 }}>
              View All →
            </Link>
          </div>

          {upcomingTasks.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '2rem 1rem', color: 'rgba(241,163,42,0.55)', fontSize: '0.85rem' }}>
              No tasks currently assigned for your course.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {upcomingTasks.map((t) => (
                <div
                  key={t.id}
                  style={{
                    padding: '1rem',
                    borderRadius: '8px',
                    backgroundColor: 'rgba(255, 255, 255, 0.03)',
                    border: '1px solid rgba(241, 163, 42, 0.18)',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: '1rem',
                  }}
                >
                  <div>
                    <h4 style={{ margin: '0 0 0.25rem 0', color: '#fff', fontSize: '0.9rem', fontWeight: 600 }}>
                      {t.title}
                    </h4>
                    <div style={{ fontSize: '0.75rem', color: 'rgba(241,163,42,0.55)' }}>
                      {t.due_date ? `Due: ${new Date(t.due_date).toLocaleDateString()}` : 'No deadline'}
                    </div>
                  </div>

                  <div>
                    {t.is_submitted ? (
                      <span style={{ fontSize: '0.75rem', padding: '3px 8px', borderRadius: '4px', background: 'rgba(241, 163, 42, 0.15)', color: 'var(--color-primary)', fontWeight: 600 }}>
                        Submitted
                      </span>
                    ) : (
                      <Link
                        to="/student/tasks"
                        className="btn-primary"
                        style={{ textDecoration: 'none', padding: '4px 10px', fontSize: '0.75rem' }}
                      >
                        Submit
                      </Link>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent Grades & Feedback */}
        <div className="glass-panel" style={{ padding: '1.5rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
            <h2 style={{ fontSize: '1.15rem', color: '#fff', margin: 0, fontWeight: 600 }}>
              Recent Submissions & Feedback
            </h2>
            <Link to="/student/submissions" style={{ color: 'var(--color-primary)', fontSize: '0.8rem', textDecoration: 'none', fontWeight: 600 }}>
              View All →
            </Link>
          </div>

          {recentSubmissions.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '2rem 1rem', color: 'rgba(241,163,42,0.55)', fontSize: '0.85rem' }}>
              You have not submitted any coursework yet.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {recentSubmissions.map((sub) => (
                <div
                  key={sub.id}
                  style={{
                    padding: '1rem',
                    borderRadius: '8px',
                    backgroundColor: 'rgba(255, 255, 255, 0.03)',
                    border: '1px solid rgba(241, 163, 42, 0.18)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.35rem' }}>
                    <h4 style={{ margin: 0, color: '#fff', fontSize: '0.9rem', fontWeight: 600 }}>
                      {sub.task_title}
                    </h4>
                    {sub.grade ? (
                      <span style={{ fontSize: '0.75rem', padding: '2px 8px', borderRadius: '4px', background: 'rgba(241, 163, 42, 0.15)', color: 'var(--color-primary)', fontWeight: 700 }}>
                        Grade: {sub.grade} ({sub.score}%)
                      </span>
                    ) : (
                      <span style={{ fontSize: '0.75rem', padding: '2px 8px', borderRadius: '4px', background: 'rgba(251, 191, 36, 0.15)', color: '#fbbf24', fontWeight: 600 }}>
                        Pending Review
                      </span>
                    )}
                  </div>

                  {sub.feedback && (
                    <p style={{ margin: '0.4rem 0 0 0', fontSize: '0.8rem', color: 'var(--color-primary)', fontStyle: 'italic', background: 'rgba(241, 163, 42, 0.15)', padding: '0.4rem 0.6rem', borderRadius: '4px' }}>
                      "{sub.feedback}"
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Enrolled Module & Instructor Dossier */}
      {course && (
        <div className="glass-panel" style={{ padding: '2rem' }}>
          <h2 style={{ fontSize: '1.25rem', color: '#fff', marginBottom: '1.25rem', fontWeight: 600 }}>
            Active Module & Faculty
          </h2>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1.5rem' }}>
            {/* Course Card */}
            <div style={{ padding: '1.25rem', borderRadius: '8px', backgroundColor: 'rgba(255, 255, 255, 0.03)', border: '1px solid rgba(241, 163, 42, 0.12)' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--color-primary)', textTransform: 'uppercase', fontWeight: 600, marginBottom: '0.4rem' }}>
                Enrolled Course
              </div>
              <h3 style={{ margin: '0 0 0.5rem 0', color: '#fff', fontSize: '1.15rem', fontWeight: 700 }}>
                {course.title}
              </h3>
              <p style={{ color: '#f0ceb3', fontSize: '0.85rem', lineHeight: '1.45', margin: 0 }}>
                {course.description || 'Comprehensive curriculum designed for mastery in Arabic syntax, morphology, and reading.'}
              </p>
            </div>

            {/* Instructor Card */}
            {instructor && (
              <div style={{ padding: '1.25rem', borderRadius: '8px', backgroundColor: 'rgba(255, 255, 255, 0.03)', border: '1px solid rgba(241, 163, 42, 0.12)', display: 'flex', gap: '1rem', alignItems: 'center' }}>
                <div
                  style={{
                    width: '60px',
                    height: '60px',
                    borderRadius: '50%',
                    backgroundColor: 'rgba(241, 163, 42, 0.12)',
                    border: '2px solid var(--color-primary)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: '1.5rem',
                    color: 'var(--color-primary)',
                    flexShrink: 0,
                  }}
                >
                  {instructor.name?.[0] || 'I'}
                </div>
                <div>
                  <div style={{ fontSize: '0.75rem', color: 'rgba(241,163,42,0.55)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                    Assigned Instructor
                  </div>
                  <h4 style={{ margin: '0.1rem 0 0.2rem 0', color: '#fff', fontSize: '1.05rem', fontWeight: 700 }}>
                    {instructor.name}
                  </h4>
                  <div style={{ fontSize: '0.8rem', color: 'var(--color-primary)', fontWeight: 600 }}>
                    {instructor.specialization || 'Classical Arabic & Quranic Studies'}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
