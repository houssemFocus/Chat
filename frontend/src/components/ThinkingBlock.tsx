import React, { useState } from 'react';
import { ChevronDown, ChevronRight, Brain } from 'lucide-react';

interface ThinkingBlockProps {
  thinking: string;
}

export const ThinkingBlock: React.FC<ThinkingBlockProps> = ({ thinking }) => {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!thinking || thinking.trim().length === 0) {
    return null;
  }

  // Determine if the agent is still thinking based on whether the thinking block is expanded implicitly or some other heuristic
  // We can assume it's still thinking if the streaming isn't fully done, but for now we'll just check if it ends with "..." or similar,
  // or default to a subtle pulse animation if it's the latest message (which we might not have context for here).
  // For a generic approach, we'll just add a "Thinking Process" label that looks modern.

  return (
    <div className={`thinking-block ${isExpanded ? 'expanded' : ''}`}>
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
        title="Click to view agent's thought process"
      >
        <div className="thinking-header-content">
          <div className="thinking-brain-container">
            <Brain size={16} className={`thinking-icon ${!isExpanded ? 'pulsing' : ''}`} />
            {!isExpanded && <div className="brain-pulse"></div>}
          </div>
          <span className="thinking-label">
            {isExpanded ? 'Processus de réflexion' : 'Réflexion en cours...'}
          </span>
          {!isExpanded && thinking.length > 0 && (
            <span className="thinking-preview">
              {thinking.length > 60 ? thinking.substring(0, 60) + '...' : thinking}
            </span>
          )}
        </div>
        <div className="thinking-toggle-icon">
          {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </div>
      </div>
      {isExpanded && (
        <div className="thinking-content" dir="auto">
          <div className="thinking-content-inner">
            {thinking}
          </div>
        </div>
      )}
    </div>
  );
};

