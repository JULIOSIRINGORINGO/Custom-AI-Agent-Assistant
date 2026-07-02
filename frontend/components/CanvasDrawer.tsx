'use client';
import { useState, useEffect } from 'react';

type ParserOutput = {
  brand?: string;
  brand_source?: string;
  color?: string;
  sizes?: { size: string; qty: number }[];
  plain_text?: string;
  requires_confirmation?: boolean;
  raw_text?: string;
  ml_confidence?: {
    overall: number;
    parser: number;
    classifier: number;
    brand: number;
    accuracy_factor: number;
    level: string;
  } | null;
  ai_insight?: string | null;
};

function ConfidenceGauge({ value, level }: { value: number; level: string }) {
  const pct = Math.round(value * 100);
  const radius = 40;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (value * circumference);

  return (
    <div className="confidence-gauge-container">
      <div className="confidence-gauge">
        <svg width="100" height="100" viewBox="0 0 100 100">
          <circle className="confidence-gauge-bg" cx="50" cy="50" r={radius} />
          <circle
            className={`confidence-gauge-fill ${level}`}
            cx="50" cy="50" r={radius}
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            style={{ animation: 'confGaugeAnim 1.2s ease forwards' }}
          />
        </svg>
        <div className="confidence-gauge-text">
          <span className="confidence-gauge-value">{pct}%</span>
          <span className="confidence-gauge-label">Confidence</span>
        </div>
      </div>
    </div>
  );
}

function ConfidenceBreakdown({ confidence }: { confidence: NonNullable<ParserOutput['ml_confidence']> }) {
  const items = [
    { label: 'Parser', value: confidence.parser, cls: 'parser' },
    { label: 'Classifier', value: confidence.classifier, cls: 'classifier' },
    { label: 'Brand', value: confidence.brand, cls: 'brand' },
    { label: 'Akurasi', value: confidence.accuracy_factor, cls: 'accuracy' },
  ];

  return (
    <div className="confidence-breakdown">
      <div className="confidence-breakdown-title">Confidence Breakdown</div>
      {items.map((item, i) => (
        <div key={i} className="breakdown-item">
          <span className="breakdown-label">{item.label}</span>
          <div className="breakdown-bar-bg">
            <div
              className={`breakdown-bar-fill ${item.cls}`}
              style={{ width: `${Math.round(item.value * 100)}%` }}
            />
          </div>
          <span className="breakdown-value">{Math.round(item.value * 100)}%</span>
        </div>
      ))}
    </div>
  );
}

export default function CanvasDrawer({
  isOpen,
  onClose,
  outputData,
  onSaveCorrection
}: {
  isOpen: boolean;
  onClose: () => void;
  outputData: ParserOutput | null;
  onSaveCorrection: (data: {
    brand: string;
    color: string;
    sizes: { size: string; qty: number }[];
    clean_output: string;
  }) => void;
}) {
  const [isEditing, setIsEditing] = useState(false);
  const [copied, setCopied] = useState(false);
  const [showToast, setShowToast] = useState(false);

  const [brand, setBrand] = useState('');
  const [color, setColor] = useState('');
  const [sizes, setSizes] = useState<{ size: string; qty: number }[]>([]);

  useEffect(() => {
    if (outputData) {
      setBrand(outputData.brand || '');
      setColor(outputData.color || '');
      setSizes(outputData.sizes || []);
    }
  }, [outputData]);

  const handleCancel = () => {
    if (outputData) {
      setBrand(outputData.brand || '');
      setColor(outputData.color || '');
      setSizes(outputData.sizes || []);
    }
    setIsEditing(false);
  };

  const handleSizeNameChange = (index: number, value: string) => {
    setSizes(prev => prev.map((s, i) => i === index ? { ...s, size: value } : s));
  };

  const handleSizeQtyChange = (index: number, value: number) => {
    setSizes(prev => prev.map((s, i) => i === index ? { ...s, qty: value } : s));
  };

  const handleDeleteSize = (index: number) => {
    setSizes(prev => prev.filter((_, i) => i !== index));
  };

  const handleAddSize = () => {
    setSizes(prev => [...prev, { size: 'S', qty: 1 }]);
  };

  const formatPlainText = (brandName: string, colorName: string, sizesList: { size: string; qty: number }[]) => {
    const parts = [brandName, colorName];
    sizesList.forEach(s => {
      parts.push(`${s.size} ${s.qty}`);
    });
    const total = sizesList.reduce((acc, curr) => acc + curr.qty, 0);
    return `${parts.join('\n')}\nTOTAL ${total} PCS`;
  };

  const handleSave = () => {
    const formatted = formatPlainText(brand, color, sizes);
    onSaveCorrection({
      brand,
      color,
      sizes,
      clean_output: formatted
    });
    setIsEditing(false);
    // Show learning toast
    setShowToast(true);
    setTimeout(() => setShowToast(false), 3000);
  };

  const handleCopy = () => {
    const textToCopy = isEditing
      ? formatPlainText(brand, color, sizes)
      : (outputData?.plain_text || '');
    if (textToCopy) {
      navigator.clipboard.writeText(textToCopy);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const mlConf = outputData?.ml_confidence;
  const totalQty = sizes.reduce((acc, s) => acc + s.qty, 0);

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
          <div className="canvas-active-content">
            {/* Confidence Gauge */}
            {mlConf && (
              <ConfidenceGauge value={mlConf.overall} level={mlConf.level} />
            )}

            {/* Badges */}
            <div className="badge-row">
              <span className={`badge ${outputData.brand_source === 'user_confirmed' ? 'success-badge' : outputData.brand_source === 'suggested' ? 'warning-badge' : 'ai-badge'}`}>
                {outputData.brand_source === 'user_confirmed' 
                  ? '✅ Dikonfirmasi' 
                  : outputData.brand_source === 'suggested' 
                  ? '💡 Disarankan AI' 
                  : '🤖 Terdeteksi AI'}
              </span>
              {outputData.requires_confirmation && (
                <span className="badge warning-badge">⚠ Perlu Konfirmasi</span>
              )}
            </div>

            {/* AI Insight */}
            {outputData.ai_insight && (
              <div className="ai-insight-box">
                <svg className="insight-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <circle cx="12" cy="12" r="10" />
                  <line x1="12" y1="16" x2="12" y2="12" />
                  <line x1="12" y1="8" x2="12.01" y2="8" />
                </svg>
                <span>{outputData.ai_insight}</span>
              </div>
            )}

            {/* Output Preview Card */}
            <div className="output-card">
              <div className="card-header">
                <span>Pratinjau</span>
                <button onClick={handleCopy} className="secondary-btn flex-center compact">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                    <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                  </svg>
                  <span>{copied ? '✓ Tersalin!' : 'Salin'}</span>
                </button>
              </div>
              <pre className="monospace-text">{outputData.plain_text}</pre>
            </div>

            {/* Confidence Breakdown */}
            {mlConf && (
              <ConfidenceBreakdown confidence={mlConf} />
            )}

            {/* Correction Card */}
            <div className="correction-card">
              <div className="card-header">
                <span>Koreksi & Pembelajaran</span>
                <button onClick={() => isEditing ? handleCancel() : setIsEditing(true)} className="secondary-btn flex-center compact">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                    <path d="M18.5 2.5a2.121 2.121 0 1 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
                  </svg>
                  <span>{isEditing ? 'Batal' : 'Edit'}</span>
                </button>
              </div>
              
              <div className="correction-form-view">
                <div className="form-group">
                  <label>Merek:</label>
                  <input 
                    type="text" 
                    className="form-input" 
                    disabled={!isEditing} 
                    value={brand} 
                    onChange={(e) => setBrand(e.target.value)} 
                  />
                </div>
                <div className="form-group">
                  <label>Warna:</label>
                  <input 
                    type="text" 
                    className="form-input" 
                    disabled={!isEditing} 
                    value={color} 
                    onChange={(e) => setColor(e.target.value)} 
                  />
                </div>
                
                <div className="form-group">
                  <label>Rincian Ukuran & Jumlah ({totalQty} pcs):</label>
                  <div className="sizes-grid">
                    {sizes.map((sz, i) => (
                      <div key={i} className="size-row">
                        <input 
                          type="text" 
                          className="form-input size-select" 
                          disabled={!isEditing} 
                          value={sz.size} 
                          onChange={(e) => handleSizeNameChange(i, e.target.value)} 
                        />
                        <input 
                          type="number" 
                          className="form-input qty-input" 
                          disabled={!isEditing} 
                          value={sz.qty} 
                          onChange={(e) => handleSizeQtyChange(i, parseInt(e.target.value) || 0)} 
                        />
                        {isEditing && (
                          <button type="button" className="delete-row-btn" onClick={() => handleDeleteSize(i)}>
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                              <line x1="18" y1="6" x2="6" y2="18" />
                              <line x1="6" y1="6" x2="18" y2="18" />
                            </svg>
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                  {isEditing && (
                    <button type="button" className="text-btn flex-center" onClick={handleAddSize}>
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <line x1="12" y1="5" x2="12" y2="19" />
                        <line x1="5" y1="12" x2="19" y2="12" />
                      </svg>
                      <span>Tambah Ukuran</span>
                    </button>
                  )}
                </div>

                {isEditing && (
                  <button type="button" className="primary-btn w-full flex-center" onClick={handleSave}>
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" />
                      <polyline points="17 21 17 13 7 13 7 21" />
                      <polyline points="7 3 7 8 15 8" />
                    </svg>
                    <span>Simpan & Ajari AI</span>
                  </button>
                )}
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Learning Toast */}
      {showToast && (
        <div className="toast-container">
          <div className="toast success">
            <span>🧠</span>
            <span>AI telah belajar dari koreksi Anda!</span>
          </div>
        </div>
      )}
    </>
  );
}
