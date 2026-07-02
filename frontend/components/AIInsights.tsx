'use client';
import { useEffect, useState } from 'react';

type MLStats = {
  total_predictions: number;
  total_corrections: number;
  correct_predictions: number;
  accuracy_percentage: number;
  learning_curve: { date: string; predictions: number; corrections: number; accuracy: number | null }[];
  brand_accuracy: { brand: string; correct: number; corrected: number; accuracy: number }[];
  status: string;
  engine_version: string;
  last_trained: string | null;
};

export default function AIInsights({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  const [stats, setStats] = useState<MLStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (isOpen) {
      setLoading(true);
      fetch('http://localhost:8000/api/ml-stats')
        .then(res => res.json())
        .then(data => {
          setStats(data);
          setLoading(false);
        })
        .catch(() => setLoading(false));
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const maxPredictions = stats
    ? Math.max(...stats.learning_curve.map(d => d.predictions), 1)
    : 1;

  return (
    <div className="ai-insights-panel">
      <div className="insights-header">
        <div className="insights-title">
          <svg className="brain-icon" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M12 2a4 4 0 0 0-4 4v1a4 4 0 0 0-4 4v1a4 4 0 0 0 4 4h1a4 4 0 0 0 4 4 4 4 0 0 0 4-4h1a4 4 0 0 0 4-4v-1a4 4 0 0 0-4-4V6a4 4 0 0 0-4-4z" />
          </svg>
          AI Insights Dashboard
        </div>
        <button className="icon-btn" onClick={onClose} aria-label="Close Insights">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </div>

      <div className="insights-body">
        {loading ? (
          <div className="insight-card full-width" style={{ alignItems: 'center', justifyContent: 'center', minHeight: 200 }}>
            <div className="thinking-dots">
              <span /><span /><span />
            </div>
            <p className="insight-sub-text" style={{ marginTop: 12 }}>Memuat data ML...</p>
          </div>
        ) : stats ? (
          <>
            {/* Accuracy Rate (Moved from Sidebar) */}
            <div className="insight-card">
              <div className="insight-card-title" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span className="status-dot" style={{ display: 'inline-block', width: '8px', height: '8px', borderRadius: '50%', backgroundColor: '#10b981', boxShadow: '0 0 8px #10b981' }} />
                AI Engine Active
              </div>
              <div className="insight-big-number">{stats.accuracy_percentage}%</div>
              <div className="insight-sub-text">Akurasi Model ({stats.status})</div>
              <div className="ai-accuracy-bar" style={{ width: '100%', height: '6px', marginTop: '6px' }}>
                <div className="ai-accuracy-fill" style={{ width: `${stats.accuracy_percentage}%` }} />
              </div>
              <div className="status-badge" style={{ marginTop: '12px' }}>
                Engine v{stats.engine_version}
              </div>
            </div>

            {/* Prediction Counter */}
            <div className="insight-card">
              <div className="insight-card-title">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M22 12h-4l-3 9L9 3l-3 9H2" /></svg>
                Statistik Prediksi
              </div>
              <div style={{ display: 'flex', gap: 24 }}>
                <div>
                  <div className="insight-big-number" style={{ fontSize: '1.8rem' }}>{stats.total_predictions}</div>
                  <div className="insight-sub-text">Total Prediksi</div>
                </div>
                <div>
                  <div className="insight-big-number" style={{ fontSize: '1.8rem' }}>{stats.total_corrections}</div>
                  <div className="insight-sub-text">Koreksi</div>
                </div>
              </div>
              <div className="insight-sub-text">
                ✅ {stats.correct_predictions} prediksi benar
              </div>
            </div>

            {/* Learning Curve */}
            <div className="insight-card full-width">
              <div className="insight-card-title">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18" /><polyline points="17 6 23 6 23 12" /></svg>
                Learning Curve (14 Hari Terakhir)
              </div>
              <div className="mini-chart">
                {stats.learning_curve.map((d, i) => {
                  const h = d.predictions > 0 ? Math.max((d.predictions / maxPredictions) * 100, 8) : 4;
                  return (
                    <div
                      key={i}
                      className={`mini-chart-bar ${d.predictions > 0 ? 'has-data' : ''}`}
                      style={{ height: `${h}%` }}
                      title={`${d.date}: ${d.predictions} prediksi${d.accuracy !== null ? `, akurasi ${d.accuracy}%` : ''}`}
                    />
                  );
                })}
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.65rem', color: 'var(--text-muted)' }}>
                <span>{stats.learning_curve[0]?.date?.slice(5)}</span>
                <span>{stats.learning_curve[stats.learning_curve.length - 1]?.date?.slice(5)}</span>
              </div>
            </div>

            {/* Brand Accuracy */}
            {stats.brand_accuracy.length > 0 && (
              <div className="insight-card full-width">
                <div className="insight-card-title">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="14" y="14" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /></svg>
                  Akurasi per Merek
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {stats.brand_accuracy.map((b, i) => (
                    <div key={i} className="breakdown-item">
                      <span className="breakdown-label" style={{ width: 140 }}>{b.brand}</span>
                      <div className="breakdown-bar-bg">
                        <div
                          className="breakdown-bar-fill brand"
                          style={{ width: `${b.accuracy}%` }}
                        />
                      </div>
                      <span className="breakdown-value">{b.accuracy}%</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="insight-card full-width" style={{ alignItems: 'center' }}>
            <p className="insight-sub-text">Gagal memuat data ML</p>
          </div>
        )}
      </div>
    </div>
  );
}
