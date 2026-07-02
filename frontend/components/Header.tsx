'use client';

export default function Header({
  toggleSidebar,
  isCollapsed,
  onToggleCanvas
}: {
  toggleSidebar: () => void;
  isCollapsed: boolean;
  onToggleCanvas?: () => void;
}) {
  return (
    <header className="app-header">
      <div className="header-left">
        <div className="header-model-badge">
          <span className="dot" />
          Arunika AI v4.0
        </div>
      </div>

      <div className="header-right">
        <button 
          className="header-btn header-btn-secondary flex-center" 
          onClick={onToggleCanvas}
          style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 14px' }}
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <line x1="15" y1="3" x2="15" y2="21" />
          </svg>
          <span>Kanvas</span>
        </button>
      </div>
    </header>
  );
}
