import React, { useState } from 'react';
import { ChevronDown, ChevronRight, Brain } from 'lucide-react';

interface ThinkingBlockProps {
  thinking: string;
}

export const ThinkingBlock: React.FC<ThinkingBlockProps> = ({ thinking }) => {
  const [isExpanded, setIsExpanded] = useState(false);

  console.log('=== DEBUG: ThinkingBlock render ===');
  console.log('DEBUG: thinking prop:', thinking);
  console.log('DEBUG: thinking length:', thinking?.length);
  console.log('DEBUG: thinking trimmed length:', thinking?.trim().length);

  if (!thinking || thinking.trim().length === 0) {
    console.log('DEBUG: ThinkingBlock returning null (no thinking content)');
    return null;
  }

  console.log('✓ DEBUG: ThinkingBlock rendering with content');

  return (
    <div className="thinking-block">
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
      >
        <div className="thinking-header-content">
          <Brain size={16} className="thinking-icon" />
          <span className="thinking-label">
            {isExpanded ? 'Thinking...' : 'Thinking'}
          </span>
        </div>
        {isExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
      </div>
      {isExpanded && (
        <div className="thinking-content">
          {thinking}
        </div>
      )}
    </div>
  );
};

