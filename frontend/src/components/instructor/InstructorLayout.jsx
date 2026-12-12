import React, { useState, useEffect } from "react";
import { Link, useLocation, Outlet } from "react-router-dom";
import {
  LayoutDashboard,
  Users,
  Calendar,
  CheckSquare,
  FileText,
  ClipboardCheck,
  BookOpen,
  BarChart2,
  Bell,
  User,
  LogOut,
  Menu,
  X,
  Lock,
  AlertCircle,
  MessageCircle,
  Video,
  PanelLeftClose,
  PanelLeftOpen
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { notificationsApi, authApi } from "../../api";
import { getAvatarUrl } from "../../api/client";
import { ThemeToggle } from "../common/ThemeToggle";
import { inputStyle } from "../common/styles";
import { InstructorFeatureTourModal, isFeatureTourCompleted } from "./InstructorFeatureTourModal";

export function InstructorLayout({ children }) {
  const { user, logout } = useAuth();
  const location = useLocation();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [showTour, setShowTour] = useState(false);

  // Automatically trigger feature tour for faculty members who completed initial setup
  useEffect(() => {
    const instructorId = user?.id || user?._id || user?.username;
    if (!user?.first_login && instructorId && !isFeatureTourCompleted(instructorId)) {
      const timer = setTimeout(() => setShowTour(true), 600);
      return () => clearTimeout(timer);
    }
  }, [user]);

  // Global listener for manual tour triggers across any instructor subview
  useEffect(() => {
    const handleOpenTour = () => setShowTour(true);
    window.addEventListener("open-emam-instructor-tour", handleOpenTour);
    return () => window.removeEventListener("open-emam-instructor-tour", handleOpenTour);
  }, []);

  // First Login Password Change Modal State
  const [showFirstLoginModal, setShowFirstLoginModal] = useState(user?.first_login || false);
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [pwdError, setPwdError] = useState("");
  const [pwdSuccess, setPwdSuccess] = useState("");
  const [pwdLoading, setPwdLoading] = useState(false);

  useEffect(() => {
    if (user?.first_login) {
      setShowFirstLoginModal(true);
    }
  }, [user]);

  useEffect(() => {
    if (user && user.role !== "instructor") return undefined;
    const fetchUnread = async () => {
      try {
        const notifs = await notificationsApi.getAll();
        const unread = notifs.filter((n) => !n.is_read).length;
        setUnreadCount(unread);
      } catch {
        // silent fallback
      }
    };
    void fetchUnread();
    const interval = setInterval(() => { void fetchUnread(); }, 30000);
    return () => clearInterval(interval);
  }, [user]);

  if (user && user.role !== "instructor") {
    return (
      <div style={{ minHeight: "80vh", display: "flex", alignItems: "center", justifyContent: "center", padding: "2rem" }}>
        <div className="glass-panel" style={{ padding: "3rem", maxWidth: "450px", textAlign: "center" }}>
          <h2 style={{ color: "#ff6b6b", marginBottom: "1rem" }}>Access Denied</h2>
          <p style={{ color: "#f0ceb3", marginBottom: "1.5rem" }}>
            This portal is exclusively reserved for Instructors. Your account ({user.role}) is not authorized.
          </p>
          <button onClick={logout} className="btn-primary" style={{ border: "none", cursor: "pointer" }}>
            Log Out
          </button>
        </div>
      </div>
    );
  }

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setPwdError("");
    setPwdSuccess("");

    if (newPassword !== confirmPassword) {
      setPwdError("New passwords do not match.");
      return;
    }
    if (newPassword.length < 6) {
      setPwdError("New password must be at least 6 characters.");
      return;
    }

    setPwdLoading(true);
    try {
      await authApi.changePassword(oldPassword, newPassword);
      setPwdSuccess("Password updated successfully! Welcome to your Instructor Portal.");
      if (user) {
        user.first_login = false;
        localStorage.setItem("user", JSON.stringify(user));
      }
      setTimeout(() => {
        setShowFirstLoginModal(false);
        setShowTour(true);
      }, 1500);
    } catch (err) {
      setPwdError(err.message || "Failed to change password. Please check current password.");
    } finally {
      setPwdLoading(false);
    }
  };

  const navItems = [
    { label: "Dashboard", path: "/instructor", icon: <LayoutDashboard size={20} /> },
    { label: "Live Classroom", path: "/instructor/classroom", icon: <Video size={20} /> },
    { label: "My Students", path: "/instructor/students", icon: <Users size={20} /> },
    { label: "Student Chat", path: "/instructor/messages", icon: <MessageCircle size={20} /> },
    { label: "My Classes", path: "/instructor/classes", icon: <Calendar size={20} /> },
    { label: "Tasks", path: "/instructor/tasks", icon: <CheckSquare size={20} /> },
    { label: "Submissions", path: "/instructor/submissions", icon: <FileText size={20} /> },
    { label: "Attendance", path: "/instructor/attendance", icon: <ClipboardCheck size={20} /> },
    { label: "Resources", path: "/instructor/resources", icon: <BookOpen size={20} /> },
    { label: "Reports", path: "/instructor/reports", icon: <BarChart2 size={20} /> },
    {
      label: "Notifications",
      path: "/instructor/notifications",
      icon: <Bell size={20} />,
      badge: unreadCount > 0 ? unreadCount : null
    },
    { label: "Profile", path: "/instructor/profile", icon: <User size={20} /> }
  ];

  return (
    <div className="portal-root">
      {/* Top Header for Mobile & Desktop */}
      <header className="portal-header">
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          {/* Hamburger Menu Toggle (Mobile only) */}
          <button
            onClick={() => setMobileOpen(!mobileOpen)}
            className="portal-mobile-toggle"
            aria-label="Toggle navigation menu"
          >
            {mobileOpen ? <X size={24} /> : <Menu size={24} />}
          </button>

          <Link to="/" style={{ textDecoration: "none", display: "flex", alignItems: "center", gap: "0.6rem" }}>
            <img src="/emam_logo.png" alt="Emam Logo" style={{ height: 32, width: 32, objectFit: "contain" }} />
            <span style={{ fontSize: "1.15rem", fontWeight: "700" }} className="gradient-text">
              Emam LMS
            </span>
          </Link>

          {/* Desktop Sidebar Collapse Toggle */}
          <button
            type="button"
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            className="hide-mobile"
            style={{
              background: "rgba(105, 14, 31, 0.5)",
              border: "1px solid rgba(241, 163, 42, 0.25)",
              color: "var(--color-primary)",
              borderRadius: "6px",
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              width: "32px",
              height: "32px",
              padding: 0,
              transition: "all 0.2s ease",
            }}
            title={sidebarCollapsed ? "Expand Sidebar" : "Collapse Sidebar"}
            aria-label="Toggle Sidebar"
          >
            {sidebarCollapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
          </button>

          <span
            className="portal-header-badge"
            style={{
              fontSize: "0.75rem",
              background: "rgba(241, 163, 42, 0.12)",
              color: "var(--color-primary)",
              padding: "3px 8px",
              borderRadius: "12px",
              fontWeight: "600",
            }}
          >
            Instructor Portal
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          {/* Light / Dark Theme Toggle */}
          <ThemeToggle />

          <Link
            to="/instructor/notifications"
            style={{
              position: "relative",
              color: "#f0ceb3",
              textDecoration: "none",
              display: "flex",
              alignItems: "center",
              padding: "6px"
            }}
            title="Notifications"
          >
            <Bell size={20} />
            {unreadCount > 0 && (
              <span
                style={{
                  position: "absolute",
                  top: "1px",
                  right: "1px",
                  backgroundColor: "#ff6b6b",
                  color: "#fff",
                  fontSize: "0.65rem",
                  borderRadius: "50%",
                  width: 16,
                  height: 16,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontWeight: "bold"
                }}
              >
                {unreadCount}
              </span>
            )}
          </Link>

          <Link
            to="/instructor/profile"
            className="hide-mobile"
            style={{
              display: "flex",
              alignItems: "center",
              textDecoration: "none",
              color: "#f0ceb3",
              background: "rgba(255, 255, 255, 0.05)",
              border: "1px solid rgba(241, 163, 42, 0.22)",
              borderRadius: "6px",
              padding: "0.32rem 0.65rem",
              fontSize: "0.84rem",
              fontWeight: "600",
            }}
            title="Instructor Profile"
          >
            <span>{user?.username || "Instructor"}</span>
          </Link>

          <button
            onClick={logout}
            style={{
              background: "rgba(105, 14, 31, 0.45)",
              color: "var(--color-primary)",
              border: "1px solid rgba(241, 163, 42, 0.35)",
              borderRadius: "6px",
              padding: "0.35rem 0.65rem",
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              gap: "0.35rem",
              fontSize: "0.8rem",
              fontWeight: "600",
              transition: "all 0.2s ease",
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = "var(--color-primary)";
              e.currentTarget.style.color = "#2c050d";
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = "rgba(105, 14, 31, 0.45)";
              e.currentTarget.style.color = "var(--color-primary)";
            }}
            title="Sign Out"
          >
            <LogOut size={15} />
            <span className="hide-mobile">Logout</span>
          </button>
        </div>
      </header>

      {/* Desktop Sidebar (Hidden on mobile via CSS) */}
      <aside
        className="portal-desktop-sidebar"
        style={{
          transform: sidebarCollapsed ? "translateX(-100%)" : "translateX(0)",
          opacity: sidebarCollapsed ? 0 : 1,
          pointerEvents: sidebarCollapsed ? "none" : "auto",
          transition: "transform 0.25s ease, opacity 0.2s ease",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "0.35rem" }}>
          {navItems.map((item) => {
            const isActive = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path}
                className={`portal-nav-item ${isActive ? "active" : ""}`}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  padding: "9px 12px",
                  borderRadius: "8px",
                  textDecoration: "none",
                  color: isActive ? "var(--color-primary)" : "#f0ceb3",
                  backgroundColor: isActive ? "rgba(241, 163, 42, 0.12)" : "transparent",
                  fontWeight: isActive ? "600" : "400",
                  fontSize: "0.9rem",
                  transition: "all 0.15s ease"
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                  {item.icon}
                  <span>{item.label}</span>
                </div>
                {item.badge && (
                  <span
                    style={{
                      background: "#ff6b6b",
                      color: "#fff",
                      fontSize: "0.7rem",
                      padding: "1px 6px",
                      borderRadius: "10px",
                      fontWeight: "bold"
                    }}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </div>

        <div style={{ borderTop: "1px solid rgba(255, 255, 255, 0.08)", paddingTop: "1rem", marginTop: "1rem" }}>
          <div style={{ fontSize: "0.75rem", color: "rgba(241, 163, 42, 0.45)", textAlign: "center" }}>
            Emam LMS Instructor Portal
          </div>
        </div>
      </aside>

      {/* Mobile Drawer (Slide-over overlay on mobile) */}
      {mobileOpen && (
        <div
          role="button"
          tabIndex={0}
          aria-label="Close mobile menu"
          className="portal-mobile-drawer-backdrop"
          onClick={() => setMobileOpen(false)}
          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ' || e.key === 'Escape') setMobileOpen(false); }}
        >
          <div
            role="presentation"
            className="portal-mobile-drawer"
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.stopPropagation()}
          >
            {/* Drawer Header */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingBottom: "1rem", borderBottom: "1px solid rgba(255, 255, 255, 0.08)" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <img src="/emam_logo.png" alt="Emam Logo" style={{ height: 26, width: 26, objectFit: "contain" }} />
                <span style={{ fontWeight: 700, color: "var(--color-primary)", fontSize: "1rem" }}>Instructor Menu</span>
              </div>
              <button
                onClick={() => setMobileOpen(false)}
                style={{
                  background: "rgba(255, 255, 255, 0.08)",
                  border: "none",
                  color: "#fff",
                  borderRadius: "50%",
                  width: "32px",
                  height: "32px",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  cursor: "pointer",
                }}
                aria-label="Close menu"
              >
                <X size={18} />
              </button>
            </div>

            {/* Instructor Info Card in Drawer */}
            <div
              style={{
                margin: "1rem 0",
                padding: "0.85rem",
                backgroundColor: "rgba(105, 14, 31, 0.35)",
                borderRadius: "10px",
                border: "1px solid rgba(241, 163, 42, 0.18)",
                display: "flex",
                alignItems: "center",
                gap: "0.75rem",
              }}
            >
              <img
                src={getAvatarUrl(user?.avatar, user?.username || "Instructor")}
                alt="Avatar"
                style={{ width: 40, height: 40, borderRadius: "50%", border: "1px solid var(--color-primary)", objectFit: "cover" }}
              />
              <div style={{ overflow: "hidden" }}>
                <div style={{ fontSize: "0.9rem", fontWeight: 600, color: "#fff", whiteSpace: "nowrap", textOverflow: "ellipsis", overflow: "hidden" }}>
                  {user?.username || "Instructor"}
                </div>
                <div style={{ fontSize: "0.75rem", color: "var(--color-primary)", fontWeight: 600 }}>
                  Role: Faculty Instructor
                </div>
              </div>
            </div>

            {/* Drawer Nav Links */}
            <div style={{ display: "flex", flexDirection: "column", gap: "0.3rem", flex: 1 }}>
              {navItems.map((item) => {
                const isActive = location.pathname === item.path;
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    className={`portal-nav-item ${isActive ? "active" : ""}`}
                    onClick={() => setMobileOpen(false)}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      padding: "10px 12px",
                      borderRadius: "8px",
                      textDecoration: "none",
                      color: isActive ? "var(--color-primary)" : "#f0ceb3",
                      backgroundColor: isActive ? "rgba(241, 163, 42, 0.12)" : "transparent",
                      fontWeight: isActive ? "600" : "400",
                      fontSize: "0.9rem",
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                      {item.icon}
                      <span>{item.label}</span>
                    </div>
                    {item.badge && (
                      <span
                        style={{
                          background: "#ff6b6b",
                          color: "#fff",
                          fontSize: "0.7rem",
                          padding: "1px 6px",
                          borderRadius: "10px",
                          fontWeight: "bold"
                        }}
                      >
                        {item.badge}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>

            {/* Drawer Actions */}
            <div style={{ borderTop: "1px solid rgba(255, 255, 255, 0.08)", paddingTop: "1rem", marginTop: "1rem", display: "flex", flexDirection: "column", gap: "0.65rem" }}>
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  setShowTour(true);
                }}
                style={{
                  width: "100%",
                  padding: "0.75rem",
                  borderRadius: "8px",
                  border: "1px solid rgba(241, 163, 42, 0.35)",
                  backgroundColor: "rgba(241, 163, 42, 0.1)",
                  color: "var(--color-primary)",
                  cursor: "pointer",
                  fontWeight: 600,
                  fontSize: "0.9rem",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "0.5rem",
                  transition: "all 0.2s ease",
                }}
              >
                Take Faculty Tour
              </button>

              <button
                onClick={logout}
                style={{
                  width: "100%",
                  padding: "0.75rem",
                  borderRadius: "8px",
                  border: "1px solid rgba(241, 163, 42, 0.35)",
                  backgroundColor: "rgba(105, 14, 31, 0.45)",
                  color: "var(--color-primary)",
                  cursor: "pointer",
                  fontWeight: 600,
                  fontSize: "0.9rem",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: "0.5rem",
                  transition: "all 0.2s ease",
                }}
              >
                <LogOut size={16} /> Sign Out
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content Area (Full width on mobile, offset on desktop) */}
      <main
        className="portal-main-content"
        style={{
          marginLeft: sidebarCollapsed ? 0 : undefined,
          width: sidebarCollapsed ? "100%" : undefined,
          transition: "margin-left 0.25s ease, width 0.25s ease",
        }}
      >
        {children || <Outlet />}
      </main>

      {/* Mandatory First-Login Password Change Modal */}
      {showFirstLoginModal && (
        <div
          style={{
            position: "fixed",
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: "rgba(0,0,0,0.85)",
            zIndex: 1000,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "1rem"
          }}
        >
          <div className="glass-panel" style={{ maxWidth: "460px", width: "100%", padding: "2rem 1.5rem" }}>
            <div style={{ textAlign: "center", marginBottom: "1.5rem" }}>
              <Lock size={40} color="var(--color-primary)" style={{ margin: "0 auto 0.8rem" }} />
              <h2 style={{ fontSize: "1.35rem", fontWeight: "700" }} className="gradient-text">
                Password Change Required
              </h2>
              <p style={{ color: "#f0ceb3", fontSize: "0.85rem", marginTop: "0.4rem" }}>
                You are currently logged in with a temporary password. Please set a strong password to activate your instructor account.
              </p>
            </div>

            {pwdError && (
              <div
                style={{
                  backgroundColor: "rgba(255, 107, 107, 0.15)",
                  border: "1px solid rgba(255, 107, 107, 0.3)",
                  color: "#ff6b6b",
                  padding: "0.8rem",
                  borderRadius: "6px",
                  fontSize: "0.85rem",
                  marginBottom: "1rem",
                  display: "flex",
                  alignItems: "center",
                  gap: "0.5rem"
                }}
              >
                <AlertCircle size={18} /> {pwdError}
              </div>
            )}

            {pwdSuccess && (
              <div
                style={{
                  backgroundColor: "rgba(78, 205, 196, 0.15)",
                  border: "1px solid rgba(78, 205, 196, 0.3)",
                  color: "var(--color-primary)",
                  padding: "0.8rem",
                  borderRadius: "6px",
                  fontSize: "0.85rem",
                  marginBottom: "1rem"
                }}
              >
                {pwdSuccess}
              </div>
            )}

            <form onSubmit={handlePasswordChange} style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
              <div>
                <label htmlFor="inst_old_password" style={{ display: "block", fontSize: "0.8rem", marginBottom: "0.35rem", color: "#f0ceb3" }}>
                  Current Temporary Password
                </label>
                <input
                  id="inst_old_password"
                  type="password"
                  value={oldPassword}
                  onChange={(e) => setOldPassword(e.target.value)}
                  required
                  style={inputStyle}
                  placeholder="Enter current password"
                />
              </div>

              <div>
                <label htmlFor="inst_new_password" style={{ display: "block", fontSize: "0.8rem", marginBottom: "0.35rem", color: "#f0ceb3" }}>
                  New Secure Password
                </label>
                <input
                  id="inst_new_password"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  style={inputStyle}
                  placeholder="Minimum 6 characters"
                />
              </div>

              <div>
                <label htmlFor="inst_confirm_password" style={{ display: "block", fontSize: "0.8rem", marginBottom: "0.35rem", color: "#f0ceb3" }}>
                  Confirm New Password
                </label>
                <input
                  id="inst_confirm_password"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  style={inputStyle}
                  placeholder="Re-enter new password"
                />
              </div>

              <button
                type="submit"
                disabled={pwdLoading}
                className="btn-primary"
                style={{ marginTop: "0.5rem", padding: "12px", width: "100%", opacity: pwdLoading ? 0.7 : 1 }}
              >
                {pwdLoading ? "Updating Password..." : "Set Password & Continue"}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Interactive Brand-Aligned Faculty Tour Modal */}
      <InstructorFeatureTourModal
        isOpen={showTour && !showFirstLoginModal}
        onClose={() => setShowTour(false)}
        userId={user?.id || user?._id || user?.username}
      />
    </div>
  );
}
