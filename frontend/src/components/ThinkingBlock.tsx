import React, { useState, useEffect, useRef } from 'react';
import { ChevronDown, ChevronRight, Brain } from 'lucide-react';

interface ThinkingBlockProps {
  thinking: string;
  isStreaming?: boolean;
}

export const ThinkingBlock: React.FC<ThinkingBlockProps> = ({ thinking, isStreaming = false }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);

  // Auto-expand while streaming so user can see live reasoning
  useEffect(() => {
    if (isStreaming) {
      setIsExpanded(true);
    }
  }, [isStreaming]);

  // Auto-scroll to bottom of thinking content while streaming
  useEffect(() => {
    if (isStreaming && isExpanded && contentRef.current) {
      contentRef.current.scrollTop = contentRef.current.scrollHeight;
    }
  }, [thinking, isStreaming, isExpanded]);

  if (!thinking || thinking.trim().length === 0) {
    return null;
  }

  return (
    <div className={`thinking-block ${isExpanded ? 'expanded' : ''} ${isStreaming ? 'streaming' : ''}`}>
      <div
        className="thinking-header"
        onClick={() => setIsExpanded(!isExpanded)}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            setIsExpanded(!isExpanded);
          }
        }}
        title="Cliquez pour voir le raisonnement"
      >
        <div className="thinking-header-content">
          <Brain size={16} className={`thinking-icon ${isStreaming ? 'pulsing' : ''}`} />
          <span className="thinking-label">
            {isStreaming ? 'Raisonnement en cours' : 'Raisonnement'}
          </span>
          {isStreaming && (
            <span className="thinking-live-badge">LIVE</span>
          )}
          <span className="thinking-preview">
            {!isExpanded && thinking.length > 0 && (
              <span className="preview-text">
                {thinking.length > 50 ? thinking.substring(0, 50) + '...' : thinking}
              </span>
            )}
          </span>
        </div>
        <div className="thinking-toggle-icon">
          {isExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        </div>
      </div>
      {isExpanded && (
        <div className="thinking-content" dir="auto" ref={contentRef}>
          <div className="thinking-content-inner">
            {thinking.split('\n').map((line, i, arr) => (
              <React.Fragment key={i}>
                {line}
                {i !== arr.length - 1 && <br />}
              </React.Fragment>
            ))}
            {isStreaming && (
              <span className="thinking-cursor" />
            )}
          </div>
        </div>
      )}
    </div>
  );
};
