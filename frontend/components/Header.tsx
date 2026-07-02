'use client';

export default function Header({
  toggleSidebar,
  isCollapsed,
  isLoggedIn,
  onLogin,
  onLogout
}: {
  toggleSidebar: () => void;
  isCollapsed: boolean;
  isLoggedIn?: boolean;
  onLogin?: () => void;
  onLogout?: () => void;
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
        {isLoggedIn ? (
          <button className="header-btn header-btn-secondary" onClick={onLogout}>Keluar</button>
        ) : (
          <>
            <button className="header-btn header-btn-primary" onClick={onLogin}>Masuk</button>
            <button className="header-btn header-btn-secondary" onClick={onLogin}>Daftar</button>
          </>
        )}
      </div>
    </header>
  );
}
