import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Scale, Send, Square, Database, RefreshCw, CheckCircle2, Brain, Tag, Search, Zap } from 'lucide-react';
import { RagJuridiqueMessage, RagJuridiqueStatus, RagQueryMode } from '../types';
import { useAuth } from '../contexts/AuthContext';
import { useRagJuridique } from '../contexts/RagJuridiqueContext';
import { ThinkingBlock } from './ThinkingBlock';

// ---------------------------------------------------------------------------
// Markdown-lite renderer (bold, code, lists, line breaks)
// ---------------------------------------------------------------------------
function renderMarkdown(text: string): string {
  let processed = text.replace(/(?:(?:[a-zA-Z]:)?[\/\\](?:[\w\-\s]+[\/\\])+)([\w\-\s]+\.pdf)/gi, '$1');

  return processed
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/`([^`]+)`/g, '<code style="background:rgba(255,255,255,0.08);padding:2px 6px;border-radius:4px;font-family:monospace;font-size:0.9em">$1</code>')
    .replace(/^### (.+)$/gm, '<h3 style="font-size:1em;font-weight:600;margin:12px 0 4px">$1</h3>')
    .replace(/^## (.+)$/gm, '<h2 style="font-size:1.1em;font-weight:700;margin:14px 0 6px">$1</h2>')
    .replace(/^- (.+)$/gm, '<li style="margin-left:16px;list-style:disc">$1</li>')
    .replace(/([a-zA-Z0-9_\-\s]+\.pdf)/gi, (match) => {
      const fileName = match.trim();
      return `<a href="/api/rag-juridique/files/download/${encodeURIComponent(fileName)}" class="pdf-link" style="color:var(--accent-color);text-decoration:underline;font-weight:500;cursor:pointer;">${fileName}</a>`;
    })
    .replace(/\n/g, '<br/>');
}

// ---------------------------------------------------------------------------
// Status step icons
// ---------------------------------------------------------------------------
const STATUS_ICONS: Record<string, React.ReactNode> = {
  'Extracting keywords...': <Tag size={13} />,
  'Extraction des mots-clés...': <Tag size={13} />,
  'Extracting keywords': <Tag size={13} />,
  'Searching knowledge graph...': <Search size={13} />,
  'Recherche dans le graphe...': <Search size={13} />,
  'Génération de la réponse...': <Brain size={13} />,
  'Generating response...': <Brain size={13} />,
};

function getStepIcon(step: string) {
  for (const key of Object.keys(STATUS_ICONS)) {
    if (step.toLowerCase().includes(key.toLowerCase().split('...')[0].toLowerCase())) {
      return STATUS_ICONS[key];
    }
  }
  return <Zap size={13} />;
}

// ---------------------------------------------------------------------------
// Live Status Panel
// ---------------------------------------------------------------------------
interface StatusPanelProps {
  steps: string[];
  isStreaming: boolean;
}

const StatusPanel: React.FC<StatusPanelProps> = ({ steps, isStreaming }) => {
  if (steps.length === 0) return null;

  return (
    <div className="rag-status-panel">
      <div className="rag-status-panel-inner">
        {steps.map((step, idx) => {
          const isActive = isStreaming && idx === steps.length - 1;
          const isDone = !isActive;
          return (
            <div
              key={idx}
              className={`rag-status-step ${isActive ? 'active' : 'done'}`}
              style={{ animationDelay: `${idx * 0.05}s` }}
            >
              <div className={`rag-status-step-icon ${isActive ? 'spinning-pulse' : 'success'}`}>
                {isDone ? <CheckCircle2 size={13} /> : getStepIcon(step)}
              </div>
              <span className="rag-status-step-text">{step}</span>
              {isActive && (
                <span className="rag-status-step-loader">
                  <span /><span /><span />
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};


// ---------------------------------------------------------------------------
// Typing indicator
// ---------------------------------------------------------------------------
const TypingDots: React.FC = () => (
  <div className="rag-typing-dots">
    <span /><span /><span />
  </div>
);

// ---------------------------------------------------------------------------
// Status badge row
// ---------------------------------------------------------------------------
interface StatusBarProps {
  status: RagJuridiqueStatus | null;
  loading: boolean;
  onRefresh: () => void;
}
const StatusBar: React.FC<StatusBarProps> = ({ status, loading, onRefresh }) => {
  if (!status && !loading) return null;
  return (
    <div className="rag-status-bar">
      {loading ? (
        <span className="rag-status-loading">
          <RefreshCw size={12} className="rag-spin" />
          Connexion…
        </span>
      ) : status ? (
        <>
          <span className={`rag-status-badge ${status.files_count > 0 ? 'ok' : 'warn'}`}>
            <Database size={11} />
            {status.files_count} doc{status.files_count !== 1 ? 's' : ''} indexé{status.files_count !== 1 ? 's' : ''}
          </span>
          <button className="rag-status-refresh" onClick={onRefresh} title="Actualiser">
            <RefreshCw size={11} />
          </button>
        </>
      ) : null}
    </div>
  );
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------
export const RagJuridiqueChat: React.FC = () => {
  const { user } = useAuth();
  const [messages, setMessages] = useState<RagJuridiqueMessage[]>([]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const queryMode: RagQueryMode = 'hybrid';
  const [status, setStatus] = useState<RagJuridiqueStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [pdfViewerUrl, setPdfViewerUrl] = useState<string | null>(null);

  const { activeConversationId, loadConversations, selectConversation } = useRagJuridique();

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const streamingMsgIdRef = useRef<string | null>(null);

  // ── Fetch status ──────────────────────────────────────────────────────────
  const fetchStatus = useCallback(async () => {
    setStatusLoading(true);
    try {
      const res = await fetch('/api/rag-juridique/status', { credentials: 'include' });
      if (res.ok) setStatus(await res.json());
    } catch {
      // backend may be unreachable — silent fail
    } finally {
      setStatusLoading(false);
    }
  }, []);

  useEffect(() => { fetchStatus(); }, [fetchStatus]);

  // ── Fetch Conversation Messages ───────────────────────────────────────────
  useEffect(() => {
    if (activeConversationId) {
      setMessages([]);
      fetch(`/api/rag-juridique/conversations/${activeConversationId}`, { credentials: 'include' })
        .then(res => { if (res.ok) return res.json(); throw new Error(); })
        .then(data => {
          if (data.messages) {
            const mapped: RagJuridiqueMessage[] = data.messages.map((m: any) => ({
              id: m.id || Math.random().toString(),
              role: m.role,
              content: m.content,
              timestamp: m.timestamp || Date.now(),
              queryMode: m.queryMode || queryMode,
              thinking: m.thinking,
              statusSteps: m.statusSteps,
              keywords: m.keywords,
            }));
            setMessages(mapped);
          }
        })
        .catch(e => console.error('Failed to load conversation messages', e));
    } else {
      setMessages([]);
    }
  }, [activeConversationId, queryMode]);

  // ── Auto-scroll ───────────────────────────────────────────────────────────
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, isStreaming]);

  // ── Auto-resize textarea ──────────────────────────────────────────────────
  useEffect(() => {
    const ta = inputRef.current;
    if (!ta) return;
    ta.style.height = 'auto';
    ta.style.height = Math.min(ta.scrollHeight, 160) + 'px';
  }, [input]);

  // ── Send message ──────────────────────────────────────────────────────────
  const handleSend = async () => {
    const text = input.trim();
    if (!text || isStreaming) return;

    const userMsg: RagJuridiqueMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: text,
      timestamp: Date.now(),
      queryMode,
    };

    const assistantMsgId = (Date.now() + 1).toString();
    streamingMsgIdRef.current = assistantMsgId;
    const assistantMsg: RagJuridiqueMessage = {
      id: assistantMsgId,
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
      isStreaming: true,
      queryMode,
      statusSteps: [],
      keywords: null,
    };

    setMessages(prev => [...prev, userMsg, assistantMsg]);
    setInput('');
    setIsStreaming(true);

    abortRef.current = new AbortController();

    try {
      const res = await fetch('/api/rag-juridique/chat/stream', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, mode: queryMode, conversation_id: activeConversationId }),
        signal: abortRef.current.signal,
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      let accumulated = '';
      let accumulatedThinking = '';
      let receivedConversationId: string | null = null;

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          const chunk = decoder.decode(value);
          const lines = chunk.split('\n');

          for (const line of lines) {
            if (!line.startsWith('data: ')) continue;
            const raw = line.slice(6).trim();
            if (raw === '[DONE]') continue;

            try {
              const parsed = JSON.parse(raw);

              if (parsed.content) {
                accumulated += parsed.content;
                setMessages(prev =>
                  prev.map(m =>
                    m.id === assistantMsgId
                      ? { ...m, content: accumulated, isStreaming: true }
                      : m
                  )
                );
              }

              if (parsed.thinking) {
                accumulatedThinking += parsed.thinking;
                setMessages(prev =>
                  prev.map(m =>
                    m.id === assistantMsgId
                      ? { ...m, thinking: accumulatedThinking, isStreaming: true }
                      : m
                  )
                );
              }

              if (parsed.status) {
                setMessages(prev =>
                  prev.map(m =>
                    m.id === assistantMsgId
                      ? { ...m, statusSteps: [...(m.statusSteps || []), parsed.status] }
                      : m
                  )
                );
              }

              if (parsed.keywords) {
                // keywords can be an object like {entities:[], years:[], concepts:[]}
                const kw = typeof parsed.keywords === 'object' && !Array.isArray(parsed.keywords)
                  ? parsed.keywords
                  : null;
                if (kw) {
                  setMessages(prev =>
                    prev.map(m =>
                      m.id === assistantMsgId
                        ? { ...m, keywords: kw }
                        : m
                    )
                  );
                }
              }

              if (parsed.error) {
                accumulated = `❌ Erreur: ${parsed.error}`;
                setMessages(prev =>
                  prev.map(m =>
                    m.id === assistantMsgId
                      ? { ...m, content: accumulated, isStreaming: false }
                      : m
                  )
                );
              }

              if (parsed.conversation_id) {
                receivedConversationId = parsed.conversation_id;
              }
            } catch {
              // partial JSON — ignore
            }
          }
        }
      }

      // Mark complete
      setMessages(prev =>
        prev.map(m =>
          m.id === assistantMsgId
            ? { ...m, content: accumulated || 'Aucune réponse reçue.', isStreaming: false }
            : m
        )
      );

      if (receivedConversationId && !activeConversationId) {
        selectConversation(receivedConversationId);
      }

      loadConversations();
    } catch (err: unknown) {
      if (err instanceof Error && err.name === 'AbortError') {
        setMessages(prev =>
          prev.map(m =>
            m.id === assistantMsgId
              ? { ...m, content: m.content || '_(génération arrêtée)_', isStreaming: false }
              : m
          )
        );
      } else {
        setMessages(prev =>
          prev.map(m =>
            m.id === assistantMsgId
              ? { ...m, content: `❌ Erreur: ${err instanceof Error ? err.message : 'Inconnue'}`, isStreaming: false }
              : m
          )
        );
      }
    } finally {
      setIsStreaming(false);
      streamingMsgIdRef.current = null;
      abortRef.current = null;
    }
  };

  const handleStop = () => {
    abortRef.current?.abort();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const clearConversation = () => {
    if (!isStreaming) setMessages([]);
  };

  const handleMessageClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const target = (e.target as HTMLElement).closest('a.pdf-link');
    if (target) {
      const href = target.getAttribute('href');
      if (href) {
        e.preventDefault();
        e.stopPropagation();
        setPdfViewerUrl(href);
      }
    }
  };

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="rag-juridique-container">
      {/* ── Header ── */}
      <div className="rag-juridique-header">
        <div className="rag-juridique-title">
          <div className="rag-juridique-icon">⚖️</div>
          <div>
            <h2>RAG Juridique</h2>
          </div>
        </div>

        <div className="rag-juridique-header-actions">
          {messages.length > 0 && !isStreaming && (
            <button className="rag-clear-btn" onClick={clearConversation} title="Effacer la conversation">
              Effacer
            </button>
          )}
        </div>
      </div>

      {/* Status bar */}
      <StatusBar status={status} loading={statusLoading} onRefresh={fetchStatus} />

      {/* Messages */}
      <div className="rag-messages-container">
        {messages.length === 0 ? (
          <div className="rag-empty-state">
            <div className="rag-empty-icon">⚖️</div>
            <h3>RAG Juridique</h3>
            <p>Posez vos questions sur les documents juridiques indexés.</p>
            <div className="rag-suggestions">
              {[
                'Quelles sont les obligations du bailleur ?',
                'Expliquez les conditions de résiliation du contrat.',
                'Quels sont les délais légaux de recours ?',
              ].map(q => (
                <button key={q} className="rag-suggestion-chip" onClick={() => setInput(q)}>
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map(msg => (
            <div key={msg.id} className={`rag-message ${msg.role}`}>
              {msg.role === 'assistant' && (
                <div className="rag-assistant-avatar">
                  <Scale size={16} />
                </div>
              )}
              <div className="rag-message-bubble" style={{ display: 'flex', flexDirection: 'column', gap: '10px', flex: 1, minWidth: 0 }}>

                {/* ── Status Steps ── */}
                {msg.statusSteps && msg.statusSteps.length > 0 && (
                  <StatusPanel steps={msg.statusSteps} isStreaming={!!msg.isStreaming} />
                )}

                {/* ── Thinking / Reasoning ── */}
                {msg.thinking && (
                  <div style={{ marginBottom: '4px', width: '100%' }}>
                    <ThinkingBlock thinking={msg.thinking} isStreaming={!!msg.isStreaming} />
                  </div>
                )}

                {/* ── Content ── */}
                {msg.isStreaming && msg.content === '' && !msg.thinking && (!msg.statusSteps || msg.statusSteps.length === 0) ? (
                  <TypingDots />
                ) : (
                  msg.content !== '' && (
                    <div
                      className="rag-message-text"
                      dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.content) }}
                      onClick={handleMessageClick}
                    />
                  )
                )}
                {msg.isStreaming && msg.content !== '' && (
                  <span className="rag-cursor" />
                )}
              </div>
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input area */}
      <div className="rag-input-area">
        <div className="rag-input-box">
          <textarea
            ref={inputRef}
            className="rag-textarea"
            placeholder="Posez votre question juridique… (Entrée pour envoyer)"
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isStreaming}
            rows={1}
          />
          <div className="rag-input-actions">
            {isStreaming ? (
              <button
                onClick={handleStop}
                className="rag-stop-btn"
                title="Arrêter la génération"
              >
                <Square size={16} fill="currentColor" />
              </button>
            ) : (
              <button
                className="rag-send-btn"
                onClick={handleSend}
                disabled={!input.trim()}
                title="Envoyer"
              >
                <Send size={18} />
              </button>
            )}
          </div>
        </div>
        <p className="rag-input-hint">
          Mode: <strong>{queryMode}</strong> · {user?.username || 'Utilisateur'}
        </p>
      </div>

      {/* PDF Modal Viewer */}
      {pdfViewerUrl && (
        <div className="modal-overlay" onClick={() => setPdfViewerUrl(null)}>
          <div className="modal-content settings-modal" style={{ width: '85vw', height: '85vh', maxWidth: 'none', padding: '0', display: 'flex', flexDirection: 'column', overflow: 'hidden' }} onClick={e => e.stopPropagation()}>
            <div className="modal-header" style={{ padding: '12px 20px' }}>
              <div className="modal-header-content">
                <div className="modal-icon">📄</div>
                <div>
                  <h2 className="modal-title">Visionneuse PDF</h2>
                  <p className="modal-subtitle">{decodeURIComponent(pdfViewerUrl.split('/').pop() || '')}</p>
                </div>
              </div>
              <button className="close-btn" onClick={() => setPdfViewerUrl(null)}>✖</button>
            </div>
            <div className="modal-body" style={{ flex: 1, padding: 0, overflow: 'hidden' }}>
              <iframe src={pdfViewerUrl} style={{ width: '100%', height: '100%', border: 'none' }} title="PDF Viewer" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
