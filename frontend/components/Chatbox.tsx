'use client';
import { useState, useRef, useEffect } from 'react';

type Message = {
  id?: number;
  sender: 'admin' | 'assistant';
  content: string;
  image?: string;
  suggestedBrands?: any[];
  suggestions?: string[];
  mlConfidence?: { overall: number; level: string } | null;
  created_at?: string;
  isStreaming?: boolean;
};

function renderMarkdown(text: string, isStreaming: boolean = false) {
  // Hide internal action and suggestion tags from the UI
  const cleanedText = text ? text.replace(/\[UPDATE_ORDER:\s*.*?\]/gi, '').replace(/\[SUGGESTIONS:\s*.*?\]/gi, '').trim() : '';

  if (!cleanedText) {
    if (isStreaming) {
      return (
        <div className="typing-indicator">
          <div className="typing-dots">
            <span></span>
            <span></span>
            <span></span>
          </div>
          <span className="typing-text">Arunika sedang berpikir...</span>
        </div>
      );
    }
    return null;
  }

  const rawBlocks = text.split('\n');
  const elements: React.ReactNode[] = [];

  let inCodeBlock = false;
  let codeBlockLines: string[] = [];
  let inTable = false;
  let tableRows: string[][] = [];

  const parseInline = (lineText: string): React.ReactNode[] => {
    let parts: React.ReactNode[] = [lineText];

    // Bold: **text**
    parts = parts.flatMap((part, pi) => {
      if (typeof part !== 'string') return [part];
      const boldRegex = /\*\*(.+?)\*\*/g;
      const res: React.ReactNode[] = [];
      let lastIdx = 0;
      let m;
      while ((m = boldRegex.exec(part)) !== null) {
        if (m.index > lastIdx) res.push(part.slice(lastIdx, m.index));
        res.push(<strong key={`b-${pi}-${m.index}`}>{m[1]}</strong>);
        lastIdx = m.index + m[0].length;
      }
      if (lastIdx < part.length) res.push(part.slice(lastIdx));
      return res.length > 0 ? res : [part];
    });

    // Italic: *text*
    parts = parts.flatMap((part, pi) => {
      if (typeof part !== 'string') return [part];
      const italicRegex = /\*(.+?)\*/g;
      const res: React.ReactNode[] = [];
      let lastIdx = 0;
      let m;
      while ((m = italicRegex.exec(part)) !== null) {
        if (m.index > lastIdx) res.push(part.slice(lastIdx, m.index));
        res.push(<em key={`i-${pi}-${m.index}`}>{m[1]}</em>);
        lastIdx = m.index + m[0].length;
      }
      if (lastIdx < part.length) res.push(part.slice(lastIdx));
      return res.length > 0 ? res : [part];
    });

    // Inline Code: `code`
    parts = parts.flatMap((part, pi) => {
      if (typeof part !== 'string') return [part];
      const codeRegex = /`(.+?)`/g;
      const res: React.ReactNode[] = [];
      let lastIdx = 0;
      let m;
      while ((m = codeRegex.exec(part)) !== null) {
        if (m.index > lastIdx) res.push(part.slice(lastIdx, m.index));
        res.push(<code key={`c-${pi}-${m.index}`} className="inline-code">{m[1]}</code>);
        lastIdx = m.index + m[0].length;
      }
      if (lastIdx < part.length) res.push(part.slice(lastIdx));
      return res.length > 0 ? res : [part];
    });

    return parts;
  };

  const renderTable = (rows: string[][], tableIdx: number) => {
    if (rows.length === 0) return null;
    const headerRow = rows[0];
    const bodyRows = rows.slice(2);

    return (
      <div key={`table-wrapper-${tableIdx}`} className="markdown-table-wrapper">
        <table className="markdown-table">
          <thead>
            <tr>
              {headerRow.map((cell, idx) => (
                <th key={`th-${idx}`}>{parseInline(cell.trim())}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {bodyRows.map((row, rIdx) => (
              <tr key={`tr-${rIdx}`}>
                {row.map((cell, cIdx) => (
                  <td key={`td-${rIdx}-${cIdx}`}>{parseInline(cell.trim())}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };

  let tableIndex = 0;
  let codeIndex = 0;

  for (let idx = 0; idx < rawBlocks.length; idx++) {
    const line = rawBlocks[idx];

    // Code blocks
    if (line.trim().startsWith('```')) {
      if (inCodeBlock) {
        inCodeBlock = false;
        const codeContent = codeBlockLines.join('\n');
        codeBlockLines = [];
        elements.push(
          <div key={`code-block-${codeIndex++}`} className="markdown-code-block">
            <div className="code-block-header">
              <span>Kode</span>
              <button 
                type="button"
                onClick={() => navigator.clipboard.writeText(codeContent)}
                className="copy-code-btn"
              >
                Salin
              </button>
            </div>
            <pre><code>{codeContent}</code></pre>
          </div>
        );
      } else {
        inCodeBlock = true;
      }
      continue;
    }

    if (inCodeBlock) {
      codeBlockLines.push(line);
      continue;
    }

    // Markdown tables
    if (line.trim().startsWith('|')) {
      inTable = true;
      const cells = line.split('|').slice(1, -1);
      tableRows.push(cells);
      continue;
    } else if (inTable) {
      inTable = false;
      elements.push(renderTable(tableRows, tableIndex++));
      tableRows = [];
    }

    // Headings
    if (line.startsWith('# ')) {
      elements.push(<h3 key={`h3-${idx}`} className="md-h1">{parseInline(line.slice(2))}</h3>);
      continue;
    }
    if (line.startsWith('## ')) {
      elements.push(<h4 key={`h4-${idx}`} className="md-h2">{parseInline(line.slice(3))}</h4>);
      continue;
    }

    // Unordered lists
    if (line.trim().startsWith('- ') || line.trim().startsWith('* ')) {
      elements.push(
        <ul key={`ul-${idx}`} className="md-ul">
          <li>{parseInline(line.trim().slice(2))}</li>
        </ul>
      );
      continue;
    }

    // Numbered lists
    const numberedMatch = line.trim().match(/^(\d+)\.\s+(.*)$/);
    if (numberedMatch) {
      elements.push(
        <ol key={`ol-${idx}`} className="md-ol" start={parseInt(numberedMatch[1])}>
          <li>{parseInline(numberedMatch[2])}</li>
        </ol>
      );
      continue;
    }

    // Paragraph
    if (line === '') {
      elements.push(<div key={`empty-${idx}`} style={{ height: '8px' }} />);
    } else {
      elements.push(
        <p key={`p-${idx}`} className="md-p">
          {parseInline(line)}
        </p>
      );
    }
  }

  if (inTable && tableRows.length > 0) {
    elements.push(renderTable(tableRows, tableIndex++));
  }

  if (isStreaming) {
    elements.push(
      <span key="streaming-cursor" className="streaming-cursor">▊</span>
    );
  }

  return elements;
}

export default function Chatbox({
  messages,
  onSubmitOrder,
  isLoading,
  onSelectSuggestedBrand,
  onCancel,
}: {
  messages: Message[];
  onSubmitOrder: (text: string, image?: string) => void;
  isLoading: boolean;
  onSelectSuggestedBrand?: (brand: string) => void;
  onCancel?: () => void;
}) {
  const [inputText, setInputText] = useState('');
  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [copiedMsgIdx, setCopiedMsgIdx] = useState<number | null>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    
    const reader = new FileReader();
    reader.onload = (event) => {
      setSelectedImage(event.target?.result as string);
    };
    reader.readAsDataURL(file);
    
    if (fileInputRef.current) {
        fileInputRef.current.value = '';
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if ((!inputText.trim() && !selectedImage) || isLoading) return;
    onSubmitOrder(inputText, selectedImage || undefined);
    setInputText('');
    setSelectedImage(null);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e as unknown as React.FormEvent);
    }
  };

  const handleCopyMessage = (content: string, index: number) => {
    const cleaned = content ? content.replace(/\[UPDATE_ORDER:\s*.*?\]/gi, '').replace(/\[SUGGESTIONS:\s*.*?\]/gi, '').trim() : '';
    navigator.clipboard.writeText(cleaned);
    setCopiedMsgIdx(index);
    setTimeout(() => setCopiedMsgIdx(null), 2000);
  };

  return (
    <main className="chatbox-container">
      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="chat-empty-state">
            <div className="ai-logo-large">
              <svg width="28" height="28" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M16 4L6 28H12L14 22H18L20 28H26L16 4Z" fill="#ffffff" />
                <circle cx="16" cy="10" r="2.5" fill="#ffffff" opacity="0.9" />
                <path d="M10 26L16 6L22 26" stroke="#ffffff" strokeWidth="0.5" opacity="0.3" fill="none" />
              </svg>
            </div>
            <h2>Apa yang ingin Anda sampaikan hari ini?</h2>
            <p>Ketik pesan atau pesanan garment Anda secara bebas — AI akan menjawab atau mengekstrak data pesanan Anda.</p>
          </div>
        ) : (
          messages.map((msg, idx) => {
            const isStreamingMsg = msg.isStreaming;

            return (
              <div key={idx} className={`message-row ${msg.sender === 'admin' ? 'admin-message' : 'assistant-message'}`}>
                <div className="message-avatar">
                  {msg.sender === 'admin' ? 'U' : (
                    <svg width="16" height="16" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
                      <path d="M16 4L6 28H12L14 22H18L20 28H26L16 4Z" fill="#ffffff" />
                      <circle cx="16" cy="10" r="2.5" fill="#ffffff" opacity="0.9" />
                      <path d="M10 26L16 6L22 26" stroke="#ffffff" strokeWidth="0.5" opacity="0.3" fill="none" />
                    </svg>
                  )}
                </div>
                <div className="message-body">
                  <div className="message-content">
                    {msg.image && (
                      <div className="message-image-container" style={{ marginBottom: '8px' }}>
                        <img src={msg.image} alt="Uploaded" style={{ maxWidth: '100%', maxHeight: '200px', borderRadius: '8px' }} />
                      </div>
                    )}
                    {msg.sender === 'assistant'
                      ? renderMarkdown(msg.content, isStreamingMsg)
                      : msg.content
                    }
                  </div>

                  {/* Actions & Timestamp metadata */}
                  <div className="message-meta-actions" style={{ display: 'flex', alignItems: 'center', gap: '12px', marginTop: '6px', fontSize: '11px', color: 'var(--text-muted)' }}>
                    <span>
                      {msg.created_at 
                        ? new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) 
                        : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </span>
                    
                    {msg.sender === 'assistant' && !isStreamingMsg && (
                      <button 
                        type="button" 
                        onClick={() => handleCopyMessage(msg.content, idx)}
                        style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '3px', padding: 0 }}
                      >
                        {copiedMsgIdx === idx ? (
                          <span style={{ color: 'var(--success)' }}>✓ Tersalin</span>
                        ) : (
                          <>
                            <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                              <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                            </svg>
                            <span>Salin</span>
                          </>
                        )}
                      </button>
                    )}
                  </div>

                  {/* Suggested Brands */}
                  {msg.suggestedBrands && msg.suggestedBrands.length > 0 && !isStreamingMsg && onSelectSuggestedBrand && (
                    <div className="suggested-brands-row">
                      {msg.suggestedBrands.map((b: any, bIdx: number) => {
                        const brandName = typeof b === 'string' ? b : b.brand;
                        const brandScore = typeof b === 'object' ? b.score : null;
                        return (
                          <button
                            key={bIdx}
                            type="button"
                            className="brand-suggest-btn"
                            onClick={() => onSelectSuggestedBrand(brandName)}
                          >
                            {brandName}
                            {brandScore && <span className="brand-score">{brandScore}%</span>}
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {/* Quick Reply Suggestions */}
                  {msg.suggestions && msg.suggestions.length > 0 && !isStreamingMsg && (
                    <div className="quick-replies-row" style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginTop: '12px' }}>
                      {msg.suggestions.map((opt: string, optIdx: number) => (
                        <button
                          key={optIdx}
                          type="button"
                          className="quick-reply-btn"
                          style={{
                            padding: '6px 14px',
                            borderRadius: '18px',
                            border: '1px solid var(--border-color)',
                            backgroundColor: 'var(--bg-primary)',
                            cursor: 'pointer',
                            fontSize: '13px',
                            color: 'var(--text-secondary)',
                            fontWeight: '600',
                            transition: 'all 0.2s',
                          }}
                          onClick={() => onSubmitOrder(opt)}
                        >
                          {opt}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}

        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-area">
        {selectedImage && (
          <div className="image-preview-area" style={{ padding: '8px 16px', borderBottom: '1px solid var(--border-color)', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <img src={selectedImage} alt="Preview" style={{ height: '40px', borderRadius: '4px' }} />
            <button type="button" onClick={() => setSelectedImage(null)} style={{ background: 'none', border: 'none', color: 'var(--text-secondary)', cursor: 'pointer', fontSize: '12px' }}>Hapus</button>
          </div>
        )}
        <form className="chat-form" onSubmit={handleSubmit}>
          <input 
            type="file" 
            accept="image/*" 
            ref={fileInputRef} 
            onChange={handleFileSelect} 
            style={{ display: 'none' }} 
          />
          <button type="button" className="input-action-btn flex-center" aria-label="Attach file" onClick={() => fileInputRef.current?.click()}>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" />
            </svg>
          </button>
          <div className="textarea-wrapper">
            <textarea
              placeholder="Ketik pesan atau upload gambar pesanan..."
              rows={1}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleKeyDown}
            />
          </div>
          <div className="input-right-actions">
            {isLoading ? (
              <button 
                type="button" 
                className="send-btn flex-center active"
                style={{ backgroundColor: '#ef4444', borderColor: '#ef4444', cursor: 'pointer' }}
                onClick={onCancel}
                aria-label="Stop generating"
              >
                <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor">
                  <rect x="4" y="4" width="16" height="16" rx="2" />
                </svg>
              </button>
            ) : (
              <button 
                type="submit" 
                className={`send-btn flex-center ${(inputText.trim() || selectedImage) ? 'active' : ''}`}
                aria-label="Send"
                disabled={isLoading || (!inputText.trim() && !selectedImage)}
              >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" style={{ transform: 'rotate(-90deg)', margin: 0 }}>
                  <line x1="12" y1="5" x2="12" y2="19" />
                  <polyline points="19 12 12 5 5 12" />
                </svg>
              </button>
            )}
          </div>
        </form>
      </div>
    </main>
  );
}
