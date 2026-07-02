'use client';
import { useEffect, useState } from 'react';

type Session = {
  id: number;
  title: string;
  total_qty: number;
  created_at: string;
  updated_at: string;
};

export default function Sidebar({
  isCollapsed,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewSession,
  toggleSidebar,
  onOpenInsights,
  isLoggedIn,
  onLogin,
  onLogout
}: {
  isCollapsed: boolean;
  sessions: Session[];
  activeSessionId: number | null;
  onSelectSession: (id: number) => void;
  onNewSession: () => void;
  toggleSidebar?: () => void;
  onOpenInsights?: () => void;
  isLoggedIn?: boolean;
  onLogin?: () => void;
  onLogout?: () => void;
}) {

  return (
    <aside className={`sidebar ${isCollapsed ? 'collapsed' : ''}`} style={{ height: '100vh' }}>
      <div className="header-sidebar">
        <div className="hide-on-collapse sidebar-logo">
          <span className="sidebar-logo-icon">A</span>
          Arunika
        </div>
        <button className="sidebar-toggle-btn" onClick={toggleSidebar} aria-label="Toggle Sidebar">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
            <line x1="9" y1="3" x2="9" y2="21" />
          </svg>
        </button>
      </div>

      <div className="sidebar-actions">
        <button className="new-chat-sidebar-btn" onClick={onNewSession}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <line x1="12" y1="5" x2="12" y2="19" />
            <line x1="5" y1="12" x2="19" y2="12" />
          </svg>
          <span className="hide-on-collapse">Chat baru</span>
        </button>
      </div>

      <div className="sidebar-nav">
        <a href="#" className="sidebar-nav-item" onClick={(e) => { e.preventDefault(); }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="8" /><line x1="21" y1="21" x2="16.65" y2="16.65" /></svg>
          <span className="hide-on-collapse">Cari chat</span>
        </a>
        {onOpenInsights && (
          <a href="#" className={`sidebar-nav-item`} onClick={(e) => { e.preventDefault(); onOpenInsights(); }}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 2a4 4 0 0 0-4 4v1a4 4 0 0 0-4 4v1a4 4 0 0 0 4 4h1a4 4 0 0 0 4 4 4 4 0 0 0 4-4h1a4 4 0 0 0 4-4v-1a4 4 0 0 0-4-4V6a4 4 0 0 0-4-4z" />
            </svg>
            <span className="hide-on-collapse">AI Insights</span>
          </a>
        )}
        <a href="#" className="sidebar-nav-item" onClick={(e) => e.preventDefault()}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
          </svg>
          <span className="hide-on-collapse">Pengaturan</span>
        </a>
      </div>

      <div className="sidebar-divider" />
      
      {isLoggedIn && (
        <>
          <div className="sidebar-section-title">Riwayat Pesanan</div>
          <ul className="session-list">
            {sessions.length === 0 ? (
              <li className="loading-placeholder">Belum ada riwayat</li>
            ) : (
              sessions.map(s => (
                <li 
                  key={s.id} 
                  className={`session-item ${activeSessionId === s.id ? 'active' : ''}`}
                  onClick={() => onSelectSession(s.id)}
                >
                  <div className="session-title">{s.title || `Pesanan #${s.id}`}</div>
                  <div className="session-meta">
                    <span>{s.total_qty} pcs</span>
                    <span>{new Date(s.created_at).toLocaleDateString()}</span>
                  </div>
                </li>
              ))
            )}
          </ul>
        </>
      )}

      <div className="sidebar-bottom">
        {isLoggedIn ? (
          <div className="sidebar-profile-card">
            <div className="profile-info">
              <div className="profile-avatar">A</div>
              <div className="profile-details">
                <span className="profile-name">Admin</span>
                <span className="profile-role">Admin Utama</span>
              </div>
            </div>
            <button className="logout-btn" onClick={onLogout} title="Keluar">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                <polyline points="16 17 21 12 16 7" />
                <line x1="21" y1="12" x2="9" y2="12" />
              </svg>
            </button>
          </div>
        ) : (
          !isCollapsed && (
            <div className="login-promo-card">
              <h3>Personalisasi rekap Anda</h3>
              <p>Masuk log untuk melihat riwayat pesanan tersimpan, serta mengakses analisis dan data kanvas secara lengkap.</p>
              <button className="login-promo-btn" onClick={onLogin}>Masuk</button>
            </div>
          )
        )}
      </div>

    </aside>
  );
}
