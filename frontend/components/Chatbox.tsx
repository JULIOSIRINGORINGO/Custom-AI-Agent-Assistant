'use client';
import { useState, useRef, useEffect, useMemo } from 'react';

type Message = {
  id?: number;
  sender: 'admin' | 'assistant';
  content: string;
  suggestedBrands?: any[];
  suggestions?: string[];
  mlConfidence?: { overall: number; level: string } | null;
};

function renderMarkdown(text: string) {
  // Simple markdown-to-JSX renderer
  const lines = text.split('\n');
  const elements: React.ReactNode[] = [];

  lines.forEach((line, lineIdx) => {
    // Process inline markdown
    let processed = line;

    // Bold: **text**
    const parts: React.ReactNode[] = [];
    const boldRegex = /\*\*(.+?)\*\*/g;
    let lastIndex = 0;
    let match;

    while ((match = boldRegex.exec(processed)) !== null) {
      if (match.index > lastIndex) {
        parts.push(processed.slice(lastIndex, match.index));
      }
      parts.push(<strong key={`b-${lineIdx}-${match.index}`}>{match[1]}</strong>);
      lastIndex = match.index + match[0].length;
    }
    if (lastIndex < processed.length) {
      parts.push(processed.slice(lastIndex));
    }
    if (parts.length === 0) parts.push(processed);

    // Handle italic: *text*
    const finalParts = parts.flatMap((part, pi) => {
      if (typeof part !== 'string') return [part];
      const italicParts: React.ReactNode[] = [];
      const italicRegex = /\*(.+?)\*/g;
      let li = 0;
      let im;
      while ((im = italicRegex.exec(part)) !== null) {
        if (im.index > li) italicParts.push(part.slice(li, im.index));
        italicParts.push(<em key={`i-${lineIdx}-${pi}-${im.index}`}>{im[1]}</em>);
        li = im.index + im[0].length;
      }
      if (li < part.length) italicParts.push(part.slice(li));
      return italicParts.length > 0 ? italicParts : [part];
    });

    if (line === '') {
      elements.push(<br key={`br-${lineIdx}`} />);
    } else {
      elements.push(
        <span key={`line-${lineIdx}`}>
          {finalParts}
          {lineIdx < lines.length - 1 && <br />}
        </span>
      );
    }
  });

  return elements;
}

export default function Chatbox({
  messages,
  onSubmitOrder,
  isLoading,
  onSelectSuggestedBrand
}: {
  messages: Message[];
  onSubmitOrder: (text: string) => void;
  isLoading: boolean;
  onSelectSuggestedBrand?: (brand: string) => void;
}) {
  const [inputText, setInputText] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [typingMessageIdx, setTypingMessageIdx] = useState<number | null>(null);
  const [typingText, setTypingText] = useState('');

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, typingText]);

  // Typing effect for the latest assistant message
  useEffect(() => {
    if (messages.length === 0) return;
    const lastMsg = messages[messages.length - 1];
    if (lastMsg.sender === 'assistant' && typingMessageIdx !== messages.length - 1) {
      setTypingMessageIdx(messages.length - 1);
      setTypingText('');
      
      const fullText = lastMsg.content;
      let charIdx = 0;
      const speed = Math.max(5, Math.min(15, 2000 / fullText.length)); // adaptive speed
      
      const timer = setInterval(() => {
        charIdx += 2; // 2 chars at a time for smoother feel
        if (charIdx >= fullText.length) {
          setTypingText(fullText);
          clearInterval(timer);
        } else {
          setTypingText(fullText.slice(0, charIdx));
        }
      }, speed);

      return () => clearInterval(timer);
    }
  }, [messages]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || isLoading) return;
    onSubmitOrder(inputText);
    setInputText('');
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e as unknown as React.FormEvent);
    }
  };

  const isTyping = (idx: number) => {
    return idx === typingMessageIdx && typingText !== messages[idx]?.content;
  };

  return (
    <main className="chatbox-container">
      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="chat-empty-state">
            <div className="ai-logo-large">A</div>
            <h2>Apa pesanan yang ingin Anda proses hari ini?</h2>
            <p>Ketik pesanan garment Anda secara bebas — AI akan mengekstrak merek, warna, ukuran, dan jumlah secara otomatis.</p>
          </div>
        ) : (
          messages.map((msg, idx) => {
            const isLastAssistant = msg.sender === 'assistant' && idx === messages.length - 1;
            const displayText = isLastAssistant && typingMessageIdx === idx
              ? typingText
              : msg.content;

            return (
              <div key={idx} className={`message-row ${msg.sender === 'admin' ? 'admin-message' : 'assistant-message'}`}>
                <div className="message-avatar">
                  {msg.sender === 'admin' ? 'A' : 'AI'}
                </div>
                <div className="message-body">
                  <div className="message-sender">{msg.sender === 'admin' ? 'Admin' : 'Arunika AI'}</div>
                  <div className="message-content" style={{ whiteSpace: 'pre-wrap' }}>
                    {msg.sender === 'assistant'
                      ? renderMarkdown(displayText)
                      : displayText
                    }
                  </div>

                  {/* Suggested Brands */}
                  {msg.suggestedBrands && msg.suggestedBrands.length > 0 && onSelectSuggestedBrand && !isTyping(idx) && (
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
                  {msg.suggestions && msg.suggestions.length > 0 && !isTyping(idx) && (
                    <div className="quick-replies-row" style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginTop: '12px' }}>
                      {msg.suggestions.map((opt: string, optIdx: number) => (
                        <button
                          key={optIdx}
                          type="button"
                          className="quick-reply-btn"
                          style={{
                            padding: '6px 14px',
                            borderRadius: '18px',
                            border: '1px solid #cbd5e1',
                            backgroundColor: '#ffffff',
                            cursor: 'pointer',
                            fontSize: '13px',
                            color: '#1e293b',
                            fontWeight: '600',
                            transition: 'all 0.2s',
                            boxShadow: '0 1px 2px rgba(0,0,0,0.05)',
                          }}
                          onClick={() => onSubmitOrder(opt)}
                          onMouseEnter={(e) => {
                            e.currentTarget.style.backgroundColor = '#f1f5f9';
                            e.currentTarget.style.borderColor = '#94a3b8';
                          }}
                          onMouseLeave={(e) => {
                            e.currentTarget.style.backgroundColor = '#ffffff';
                            e.currentTarget.style.borderColor = '#cbd5e1';
                          }}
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

        {/* Thinking Indicator */}
        {isLoading && (
          <div className="message-row assistant-message">
            <div className="message-avatar">AI</div>
            <div className="message-body">
              <div className="message-sender">Arunika AI</div>
              <div className="thinking-indicator">
                <div className="thinking-dots">
                  <span /><span /><span />
                </div>
                <span className="thinking-text">Menganalisis pesanan Anda...</span>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-area">
        <form className="chat-form" onSubmit={handleSubmit}>
          <button type="button" className="input-action-btn flex-center" aria-label="Attach file">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <line x1="12" y1="5" x2="12" y2="19" />
              <line x1="5" y1="12" x2="19" y2="12" />
            </svg>
          </button>
          <div className="textarea-wrapper">
            <textarea
              placeholder="Ketikkan pesanan di sini..."
              required
              rows={1}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleKeyDown}
            />
          </div>
          <div className="input-right-actions">
            <button type="button" className="input-action-btn flex-center" aria-label="Use microphone">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
                <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                <line x1="12" y1="19" x2="12" y2="23" />
                <line x1="8" y1="23" x2="16" y2="23" />
              </svg>
            </button>
            <button 
              type="submit" 
              className={`send-btn flex-center ${inputText.trim() ? 'active' : ''}`}
              aria-label="Send"
              disabled={isLoading || !inputText.trim()}
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" style={{ transform: 'rotate(-90deg)', margin: 0 }}>
                <line x1="12" y1="5" x2="12" y2="19" />
                <polyline points="19 12 12 5 5 12" />
              </svg>
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}
