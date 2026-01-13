import React, { useState, useRef } from 'react';
import { Play, Square, RotateCcw, Download, ArrowLeft } from 'lucide-react';
import { ModelComparisonSelector } from './ModelComparisonSelector';
import { ModelComparisonResults } from './ModelComparisonResults';
import { ModelComparisonResult, ModelComparisonStreamEvent, SavedComparison } from '../types';
import { useChat } from '../contexts/ChatContext';
import { useAuth } from '../contexts/AuthContext';

interface ModelComparisonContainerProps {
  onBack?: () => void;
}

export const ModelComparisonContainer: React.FC<ModelComparisonContainerProps> = ({ onBack }) => {
  const { settings } = useChat();
  const { authToken } = useAuth();
  const [selectedModels, setSelectedModels] = useState<string[]>([]);
  const [prompt, setPrompt] = useState('');
  const [isRunning, setIsRunning] = useState(false);
  const [results, setResults] = useState<Record<string, ModelComparisonResult>>({});
  const [hasRun, setHasRun] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  const canStart = selectedModels.length >= 2 && prompt.trim().length > 0 && !isRunning;

  const initializeResults = () => {
    const initialResults: Record<string, ModelComparisonResult> = {};
    selectedModels.forEach(model => {
      initialResults[model] = {
        model,
        content: '',
        status: 'pending',
      };
    });
    setResults(initialResults);
  };

  const handleStart = async () => {
    if (!canStart) return;

    initializeResults();
    setIsRunning(true);
    setHasRun(true);
    abortControllerRef.current = new AbortController();

    try {
      const response = await fetch('/api/chat/compare', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`,
        },
        body: JSON.stringify({
          prompt: prompt.trim(),
          models: selectedModels,
          temperature: settings.temperature ?? 0.3,
        }),
        signal: abortControllerRef.current.signal,
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.error || 'Failed to start comparison');
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          const chunk = decoder.decode(value);
          const lines = chunk.split('\n');

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              try {
                const event: ModelComparisonStreamEvent = JSON.parse(line.slice(6));
                handleStreamEvent(event);
              } catch (e) {
                console.error('Error parsing stream event:', e);
              }
            }
          }
        }
      }
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        console.log('Comparison stopped by user');
      } else {
        console.error('Comparison error:', error);
      }
    } finally {
      setIsRunning(false);
      abortControllerRef.current = null;
    }
  };

  const handleStreamEvent = (event: ModelComparisonStreamEvent) => {
    if (event.type === 'done') return;

    setResults(prev => {
      const current = prev[event.model] || {
        model: event.model,
        content: '',
        status: 'pending' as const,
      };

      switch (event.type) {
        case 'start':
          return {
            ...prev,
            [event.model]: { ...current, status: 'streaming', startTime: event.timestamp },
          };
        case 'content':
          return {
            ...prev,
            [event.model]: { ...current, content: current.content + (event.content || ''), status: 'streaming' },
          };
        case 'complete':
          return {
            ...prev,
            [event.model]: { ...current, status: 'complete', metrics: event.metrics, endTime: event.timestamp },
          };
        case 'error':
          return {
            ...prev,
            [event.model]: { ...current, status: 'error', error: event.error },
          };
        default:
          return prev;
      }
    });
  };

  const handleStop = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  const handleReset = () => {
    setResults({});
    setHasRun(false);
  };

  const handleRerun = () => {
    handleStart();
  };

  const handleExport = () => {
    const comparison: SavedComparison = {
      id: Date.now().toString(),
      prompt,
      models: selectedModels,
      results: Object.values(results),
      createdAt: Date.now(),
    };

    const blob = new Blob([JSON.stringify(comparison, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `model-comparison-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="model-comparison-container">
      <div className="comparison-header">
        {onBack && (
          <button className="back-btn" onClick={onBack} title="Back to chat">
            <ArrowLeft size={18} />
          </button>
        )}
        <div className="header-content">
          <h2>🔬 Model Comparison</h2>
          <p>Compare responses from multiple AI models side-by-side</p>
        </div>
      </div>

      <div className="comparison-body">
        <div className="comparison-sidebar">
          <ModelComparisonSelector
            selectedModels={selectedModels}
            onModelsChange={setSelectedModels}
            disabled={isRunning}
          />

          <div className="prompt-section">
            <label htmlFor="comparison-prompt">Enter your prompt:</label>
            <textarea
              id="comparison-prompt"
              className="prompt-input"
              placeholder="Enter the prompt you want to test across models..."
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={isRunning}
              rows={4}
            />
          </div>

          <div className="action-buttons">
            {!isRunning ? (
              <>
                <button
                  className="btn btn-primary start-btn"
                  onClick={handleStart}
                  disabled={!canStart}
                >
                  <Play size={16} />
                  Start Comparison
                </button>
                {hasRun && (
                  <>
                    <button className="btn btn-secondary" onClick={handleRerun}>
                      <RotateCcw size={16} />
                      Re-run
                    </button>
                    <button className="btn btn-secondary" onClick={handleReset}>
                      <Square size={16} />
                      Reset
                    </button>
                  </>
                )}
              </>
            ) : (
              <button className="btn btn-danger stop-btn" onClick={handleStop}>
                <Square size={16} />
                Stop
              </button>
            )}

            {hasRun && !isRunning && Object.keys(results).length > 0 && (
              <button className="btn btn-secondary export-btn" onClick={handleExport}>
                <Download size={16} />
                Export Results
              </button>
            )}
          </div>
        </div>

        <div className="comparison-results">
          {hasRun ? (
            <ModelComparisonResults results={results} models={selectedModels} />
          ) : (
            <div className="empty-results">
              <div className="empty-icon">🔬</div>
              <h3>Ready to Compare</h3>
              <p>Select 2-4 models, enter a prompt, and click "Start Comparison" to see how different models respond.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

