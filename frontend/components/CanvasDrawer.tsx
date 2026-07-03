'use client';
import { useState } from 'react';

type ParserOutput = {
  plain_text?: string;
};

export default function CanvasDrawer({
  isOpen,
  onClose,
  outputData,
}: {
  isOpen: boolean;
  onClose: () => void;
  outputData: ParserOutput | null;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    const textToCopy = outputData?.plain_text || '';
    if (textToCopy) {
      navigator.clipboard.writeText(textToCopy);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <>
      <section className={`canvas-drawer ${!isOpen ? 'collapsed' : ''}`}>
        <div className="drawer-header">
          <h2 className="drawer-title">
            <svg className="canvas-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
              <line x1="9" y1="9" x2="15" y2="9" />
              <line x1="9" y1="13" x2="15" y2="13" />
              <line x1="9" y1="17" x2="13" y2="17" />
            </svg>
            Kanvas
          </h2>
          <button className="icon-btn hidden-on-desktop" onClick={onClose} aria-label="Close Canvas">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        {!outputData ? (
          <div className="canvas-empty-state">
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1">
              <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
              <line x1="9" y1="9" x2="15" y2="9" />
              <line x1="9" y1="13" x2="15" y2="13" />
              <line x1="9" y1="17" x2="13" y2="17" />
            </svg>
            <p>Belum ada pesanan yang diproses.<br/>Kirim teks pesanan untuk melihat hasil di sini.</p>
          </div>
        ) : (
          <div className="canvas-active-content" style={{ padding: '20px', display: 'flex', flexDirection: 'column', height: 'calc(100% - 60px)', gap: '16px' }}>
            {/* Output Preview Card */}
            <div className="output-card" style={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
              <div className="card-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px', flexShrink: 0 }}>
                <span>Pratinjau Hasil Rekap</span>
                <button onClick={handleCopy} className="secondary-btn flex-center compact">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                    <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                  </svg>
                  <span style={{ marginLeft: '6px' }}>{copied ? '✓ Tersalin!' : 'Salin Rekap'}</span>
                </button>
              </div>
              <pre className="monospace-text" style={{ 
                flex: 1, 
                whiteSpace: 'pre-wrap', 
                wordBreak: 'break-all', 
                backgroundColor: 'var(--bg-secondary)', 
                padding: '16px', 
                borderRadius: '8px', 
                fontSize: '14px',
                color: 'var(--text-primary)',
                fontFamily: 'var(--font-mono)',
                border: '1px solid var(--border-color)',
                margin: 0,
                overflowY: 'auto'
              }}>{outputData.plain_text}</pre>
            </div>
          </div>
        )}
      </section>
    </>
  );
}
