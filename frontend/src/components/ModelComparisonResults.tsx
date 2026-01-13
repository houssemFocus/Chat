import React from 'react';
import { Clock, Zap, FileText, Activity, AlertCircle, Loader2 } from 'lucide-react';
import { ModelComparisonResult } from '../types';
import { getModelInfo } from '../utils/modelInfo';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface ModelComparisonResultsProps {
  results: Record<string, ModelComparisonResult>;
  models: string[];
}

export const ModelComparisonResults: React.FC<ModelComparisonResultsProps> = ({
  results,
  models,
}) => {
  const getStatusIcon = (status: ModelComparisonResult['status']) => {
    switch (status) {
      case 'pending':
        return <Clock size={16} className="status-icon pending" />;
      case 'streaming':
        return <Loader2 size={16} className="status-icon streaming spinning" />;
      case 'complete':
        return <Zap size={16} className="status-icon complete" />;
      case 'error':
        return <AlertCircle size={16} className="status-icon error" />;
    }
  };

  const formatTime = (seconds: number) => {
    if (seconds < 1) return `${(seconds * 1000).toFixed(0)}ms`;
    return `${seconds.toFixed(2)}s`;
  };

  const gridClass = `results-grid models-${models.length}`;

  return (
    <div className="model-comparison-results">
      <div className={gridClass}>
        {models.map((model) => {
          const result = results[model] || {
            model,
            content: '',
            status: 'pending' as const,
          };
          const modelInfo = getModelInfo(model);

          return (
            <div key={model} className={`result-card ${result.status}`}>
              <div className="result-header">
                <div className="result-model">
                  <span className="model-icon">{modelInfo.icon}</span>
                  <span className="model-name">{model.split(':')[0]}</span>
                  {modelInfo.size && <span className="model-size">{modelInfo.size}</span>}
                </div>
                <div className="result-status">
                  {getStatusIcon(result.status)}
                  <span className="status-text">
                    {result.status === 'pending' && 'Waiting...'}
                    {result.status === 'streaming' && 'Generating...'}
                    {result.status === 'complete' && 'Complete'}
                    {result.status === 'error' && 'Error'}
                  </span>
                </div>
              </div>

              {result.metrics && (
                <div className="result-metrics">
                  <div className="metric" title="Time to first token">
                    <Clock size={12} />
                    <span>TTFT: {formatTime(result.metrics.time_to_first_token)}</span>
                  </div>
                  <div className="metric" title="Total time">
                    <Activity size={12} />
                    <span>Total: {formatTime(result.metrics.total_time)}</span>
                  </div>
                  <div className="metric" title="Tokens per second">
                    <Zap size={12} />
                    <span>{result.metrics.tokens_per_second} tok/s</span>
                  </div>
                  <div className="metric" title="Response length">
                    <FileText size={12} />
                    <span>{result.metrics.response_length} chars</span>
                  </div>
                </div>
              )}

              <div className="result-content">
                {result.error ? (
                  <div className="error-content">
                    <AlertCircle size={16} />
                    <span>{result.error}</span>
                  </div>
                ) : result.content ? (
                  <div className="markdown-content">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {result.content}
                    </ReactMarkdown>
                  </div>
                ) : result.status === 'pending' ? (
                  <div className="pending-content">
                    <div className="typing-dots">
                      <span></span>
                      <span></span>
                      <span></span>
                    </div>
                    <span>Waiting to start...</span>
                  </div>
                ) : (
                  <div className="streaming-content">
                    <div className="typing-dots">
                      <span></span>
                      <span></span>
                      <span></span>
                    </div>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

