import React, { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  Users,
  Calendar,
  FileText,
  CheckSquare,
  ClipboardCheck,
  Bell,
  ArrowRight,
  Plus,
  AlertCircle,
  Video
} from "lucide-react";
import { instructorsApi, submissionsApi } from "../../api";
import { useAuth } from "../../context/AuthContext";
import { ClassProgressBar } from "../../components/common/ClassProgressBar";

export function InstructorDashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState({
    total_students: 0,
    active_classes: 0,
    total_classes: 24,
    completed_classes: 0,
    remaining_classes: 24,
    course_progress_percent: 0,
    pending_submissions: 0,
    tasks_assigned: 0,
    attendance_today: 0,
    unread_notifications: 0
  });
  const [classes, setClasses] = useState([]);
  const [pendingSubmissions, setPendingSubmissions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchDashboardData = async () => {
      setLoading(true);
      try {
        const [statsData, classesData, subsData] = await Promise.all([
          instructorsApi.getDashboardStats().catch(() => ({})),
          instructorsApi.getMyClasses().catch(() => []),
          submissionsApi.getAll({ status: "submitted" }).catch(() => [])
        ]);

        setStats({
          total_students: statsData.total_students || 0,
          active_classes: statsData.active_classes || 0,
          total_classes: statsData.total_classes || 24,
          completed_classes: statsData.completed_classes || 0,
          remaining_classes: statsData.remaining_classes ?? (statsData.total_classes || 24),
          course_progress_percent: statsData.course_progress_percent || 0,
          pending_submissions: statsData.pending_submissions || subsData.length || 0,
          tasks_assigned: statsData.tasks_assigned || 0,
          attendance_today: statsData.attendance_today || 0,
          unread_notifications: statsData.unread_notifications || 0
        });
        setClasses(classesData);
        setPendingSubmissions(subsData.slice(0, 5));
      } catch (err) {
        setError(err.message || "Failed to load dashboard metrics.");
      } finally {
        setLoading(false);
      }
    };

    void fetchDashboardData();
  }, []);

  const statCards = [
    { title: "My Students", value: stats.total_students, icon: <Users size={22} color="var(--color-primary)" />, link: "/instructor/students" },
    { title: "Active Classes", value: stats.active_classes, icon: <Calendar size={22} color="var(--color-primary)" />, link: "/instructor/classes" },
    { title: "Course Progress", value: `${stats.completed_classes}/${stats.total_classes}`, subtitle: `${stats.remaining_classes} remaining (${stats.course_progress_percent}%)`, icon: <Video size={22} color="var(--color-primary)" />, link: "/instructor/classes" },
    { title: "Pending Grading", value: stats.pending_submissions, icon: <FileText size={22} color="#ffb86c" />, link: "/instructor/submissions" },
    { title: "Tasks Assigned", value: stats.tasks_assigned, icon: <CheckSquare size={22} color="#a29bfe" />, link: "/instructor/tasks" },
    { title: "Attendance Today", value: stats.attendance_today, icon: <ClipboardCheck size={22} color="#55efc4" />, link: "/instructor/attendance" },
    { title: "Unread Alerts", value: stats.unread_notifications, icon: <Bell size={22} color="#ff7675" />, link: "/instructor/notifications" }
  ];

  if (loading) {
    return (
      <div style={{ padding: "3rem", textAlign: "center" }}>
        <p style={{ color: "var(--color-primary)", fontSize: "1.2rem" }}>Loading Instructor Dashboard...</p>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "2rem" }}>
      {/* Header Banner */}
      <div
        className="glass-panel"
        style={{
          padding: "2rem",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "1rem"
        }}
      >
        <div>
          <h1 style={{ fontSize: "1.8rem", fontWeight: "700", marginBottom: "0.4rem" }} className="gradient-text">
            Welcome, {user?.username || "Instructor"}!
          </h1>
          <p style={{ color: "#f0ceb3", fontSize: "0.95rem", margin: 0 }}>
            Here is your daily operational summary for Emam.
          </p>

          <button
            type="button"
            onClick={() => window.dispatchEvent(new CustomEvent('open-emam-instructor-tour'))}
            style={{
              marginTop: '0.85rem',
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
            Take Faculty Tour
          </button>
        </div>
        <div style={{ display: "flex", gap: "0.8rem", flexWrap: "wrap" }}>
          <Link
            to="/instructor/classroom"
            className="btn-primary"
            style={{ textDecoration: "none", display: "flex", alignItems: "center", gap: "0.5rem" }}
          >
            <Video size={18} /> Launch Live Classroom
          </Link>
          <Link to="/instructor/tasks" className="glass-panel" style={{ textDecoration: "none", display: "flex", alignItems: "center", gap: "0.5rem", padding: "10px 18px", color: "#fff", fontSize: "0.9rem", border: "1px solid rgba(241, 163, 42, 0.18)" }}>
            <Plus size={18} /> New Task
          </Link>
          <Link
            to="/instructor/attendance"
            style={{
              padding: "10px 18px",
              backgroundColor: "rgba(255,255,255,0.08)",
              border: "1px solid rgba(241, 163, 42, 0.18)",
              color: "#fff",
              borderRadius: "8px",
              textDecoration: "none",
              fontSize: "0.9rem",
              display: "flex",
              alignItems: "center",
              gap: "0.5rem"
            }}
          >
            <ClipboardCheck size={18} /> Mark Attendance
          </Link>
        </div>
      </div>

      {error && (
        <div
          style={{
            backgroundColor: "rgba(255, 107, 107, 0.15)",
            border: "1px solid rgba(255, 107, 107, 0.3)",
            color: "#ff6b6b",
            padding: "1rem",
            borderRadius: "8px",
            display: "flex",
            alignItems: "center",
            gap: "0.6rem"
          }}
        >
          <AlertCircle size={20} /> {error}
        </div>
      )}

      {/* Summary Stat Cards */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
          gap: "1.2rem"
        }}
      >
        {statCards.map((card, idx) => (
          <Link
            key={idx}
            to={card.link}
            className="glass-panel"
            style={{
              padding: "1.5rem",
              textDecoration: "none",
              color: "inherit",
              display: "flex",
              flexDirection: "column",
              gap: "0.8rem",
              transition: "transform 0.2s ease"
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ fontSize: "0.9rem", color: "#f0ceb3" }}>{card.title}</span>
              {card.icon}
            </div>
            <div style={{ fontSize: "2rem", fontWeight: "700", color: "#fff" }}>{card.value}</div>
            {card.subtitle && (
              <div style={{ fontSize: "0.78rem", color: "#f0ceb3", marginTop: "-0.35rem" }}>{card.subtitle}</div>
            )}
            <div style={{ fontSize: "0.8rem", color: "var(--color-primary)", display: "flex", alignItems: "center", gap: "0.3rem" }}>
              View details <ArrowRight size={14} />
            </div>
          </Link>
        ))}
      </div>

      {/* Two Column Layout: Classes & Pending Submissions */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))",
          gap: "1.5rem"
        }}
      >
        {/* Classes Schedule */}
        <div className="glass-panel" style={{ padding: "1.8rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.2rem" }}>
            <h3 style={{ fontSize: "1.2rem", fontWeight: "600" }}>My Active Classes</h3>
            <Link to="/instructor/classes" style={{ color: "var(--color-primary)", textDecoration: "none", fontSize: "0.85rem" }}>
              View all
            </Link>
          </div>

          {classes.length === 0 ? (
            <p style={{ color: "#888", fontSize: "0.9rem" }}>No classes or slots assigned yet.</p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.8rem" }}>
              {classes.slice(0, 4).map((c, i) => (
                <div
                  key={i}
                  style={{
                    backgroundColor: "rgba(255,255,255,0.04)",
                    padding: "1rem",
                    borderRadius: "8px",
                    display: "flex",
                    flexDirection: "column",
                    gap: "0.45rem"
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
                    <div>
                      <div style={{ fontWeight: "600", fontSize: "0.95rem" }}>{c.days}</div>
                      <div style={{ fontSize: "0.85rem", color: "#f0ceb3" }}>{c.time}</div>
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap", justifyContent: "flex-end" }}>
                      {c.is_live && (
                        <span
                          style={{
                            background: "rgba(241, 163, 42, 0.15)",
                            color: "var(--color-primary)",
                            padding: "3px 8px",
                            borderRadius: "6px",
                            fontSize: "0.75rem",
                            fontWeight: "700"
                          }}
                        >
                          ● LIVE NOW
                        </span>
                      )}
                      <span
                        style={{
                          background: "rgba(241, 163, 42, 0.12)",
                          color: "var(--color-primary)",
                          padding: "3px 10px",
                          borderRadius: "12px",
                          fontSize: "0.8rem",
                          fontWeight: "600"
                        }}
                      >
                        {c.students_count} {c.students_count === 1 ? "student" : "students"}
                      </span>
                      <Link
                        to={`/instructor/classroom?slot_id=${c.slot_id}&auto_start=true`}
                        className={c.is_live ? "btn-primary" : "glass-panel"}
                        style={{
                          padding: "5px 12px",
                          fontSize: "0.8rem",
                          textDecoration: "none",
                          borderRadius: "6px",
                          fontWeight: 600,
                          color: "var(--color-primary)",
                          backgroundColor: c.is_live ? undefined : "rgba(105, 14, 31, 0.45)",
                          border: "1px solid rgba(241, 163, 42, 0.35)",
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "6px",
                          transition: "all 0.2s"
                        }}
                      >
                        <Video size={13} />
                        {c.is_live ? "Join Live" : "Launch Class"}
                      </Link>
                    </div>
                  </div>
                  <ClassProgressBar
                    progress={c.class_progress}
                    label={c.course_name || "Course Classes"}
                    compact
                  />
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Pending Submissions */}
        <div className="glass-panel" style={{ padding: "1.8rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.2rem" }}>
            <h3 style={{ fontSize: "1.2rem", fontWeight: "600" }}>Submissions Awaiting Review</h3>
            <Link to="/instructor/submissions" style={{ color: "var(--color-primary)", textDecoration: "none", fontSize: "0.85rem" }}>
              View all
            </Link>
          </div>

          {pendingSubmissions.length === 0 ? (
            <div style={{ textAlign: "center", padding: "1.5rem", color: "#888" }}>
              <ClipboardCheck size={36} color="var(--color-primary)" style={{ margin: "0 auto 0.5rem", opacity: 0.6 }} />
              <p style={{ fontSize: "0.9rem" }}>No pending submissions to grade right now.</p>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.8rem" }}>
              {pendingSubmissions.map((sub) => (
                <div
                  key={sub.id}
                  style={{
                    backgroundColor: "rgba(255,255,255,0.04)",
                    padding: "1rem",
                    borderRadius: "8px",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center"
                  }}
                >
                  <div>
                    <div style={{ fontWeight: "600", fontSize: "0.95rem" }}>{sub.student_name || "Student"}</div>
                    <div style={{ fontSize: "0.8rem", color: "#f0ceb3" }}>{sub.task_title || "Assignment"}</div>
                  </div>
                  <Link
                    to="/instructor/submissions"
                    className="btn-primary"
                    style={{
                      padding: "6px 14px",
                      fontSize: "0.8rem",
                      textDecoration: "none"
                    }}
                  >
                    Grade Now
                  </Link>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
