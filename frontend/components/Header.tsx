'use client';

export default function Header({ toggleSidebar, isCollapsed }: { toggleSidebar: () => void; isCollapsed: boolean }) {
  return (
    <header className="app-header">
      <div className="header-left">
        <div className="header-model-badge">
          <span className="dot" />
          Arunika AI v4.0
        </div>
      </div>

      <div className="header-right">
        <button className="header-btn header-btn-primary">Masuk</button>
        <button className="header-btn header-btn-secondary">Daftar</button>
      </div>
    </header>
  );
}
