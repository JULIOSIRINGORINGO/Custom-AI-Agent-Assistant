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
  onOpenInsights
}: {
  isCollapsed: boolean;
  sessions: Session[];
  activeSessionId: number | null;
  onSelectSession: (id: number) => void;
  onNewSession: () => void;
  toggleSidebar?: () => void;
  onOpenInsights?: () => void;
}) {
  const [accuracy, setAccuracy] = useState<number | null>(null);

  useEffect(() => {
    fetch('http://localhost:8000/api/ml-stats')
      .then(res => res.json())
      .then(data => {
        if (data && typeof data.accuracy_percentage === 'number') {
          setAccuracy(data.accuracy_percentage);
        }
      })
      .catch(() => {});
  }, [sessions]); // Re-fetch when sessions change (after new orders)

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

      {/* AI Status Card */}
      <div className="sidebar-bottom">
        <div className="ai-status-card">
          <div className="ai-status-header">
            <span className="ai-status-dot" />
            <span className="hide-on-collapse">AI Engine Active</span>
          </div>
          <div className="ai-status-text hide-on-collapse">
            {accuracy !== null 
              ? `Akurasi model: ${accuracy}%` 
              : 'Memuat status AI...'
            }
          </div>
          {accuracy !== null && (
            <div className="ai-accuracy-bar hide-on-collapse">
              <div className="ai-accuracy-fill" style={{ width: `${accuracy}%` }} />
            </div>
          )}
        </div>
      </div>
    </aside>
  );
}
