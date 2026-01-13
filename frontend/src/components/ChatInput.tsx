import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Send, Globe, Square, X, Loader2, Sparkles, Upload, Wand2 } from 'lucide-react';
import { FileUpload, FileUploadRef } from './FileUpload';
import { FileAttachment } from '../types';
import { useChat } from '../contexts/ChatContext';
import { useTranslation } from '../i18n';
import { AUTO_SELECT_MODEL } from '../utils/modelInfo';

interface ChatInputProps {
  onSend: (message: string, attachments?: FileAttachment[]) => void;
  disabled?: boolean;
  conversationId?: string; // Track conversation changes
  isStreaming?: boolean;
  onStop?: () => void;
}

export const ChatInput: React.FC<ChatInputProps> = ({ onSend, disabled, conversationId, isStreaming, onStop }) => {
  const { settings, updateSettings } = useChat();
  const { t } = useTranslation();
  const [input, setInput] = useState('');
  const [attachments, setAttachments] = useState<FileAttachment[]>([]);
  const [isDragOver, setIsDragOver] = useState(false);
  const [isEnhancing, setIsEnhancing] = useState(false);
  const dragCounterRef = useRef(0);
  const [summaryModal, setSummaryModal] = useState<{
    visible: boolean;
    filename: string;
    summary: string;
    loading: boolean;
    progress?: string;
  }>({ visible: false, filename: '', summary: '', loading: false });
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileUploadRef = useRef<FileUploadRef>(null);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${textareaRef.current.scrollHeight}px`;
    }
  }, [input]);

  // Clear files when conversation changes
  useEffect(() => {
    setAttachments([]);
    fileUploadRef.current?.clearFiles();
  }, [conversationId]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if ((input.trim() || attachments.length > 0) && !disabled) {
      onSend(input.trim(), attachments);
      setInput('');
      setAttachments([]);
      // Clear files from FileUpload component after sending
      fileUploadRef.current?.clearFiles();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const handleFilesProcessed = (files: FileAttachment[]) => {
    setAttachments(files);
  };

  const toggleWebSearch = () => {
    updateSettings({ webSearch: !settings.webSearch });
  };

  const toggleAgenticMode = () => {
    const newAgenticMode = !settings.agenticMode;

    // If enabling agentic mode and current model is auto-select,
    // switch to a default model since auto-select is not supported in agentic mode
    if (newAgenticMode && settings.model === AUTO_SELECT_MODEL) {
      updateSettings({
        agenticMode: newAgenticMode,
        model: 'gpt-oss:20b'  // Use a capable default for agentic tasks
      });
    } else {
      updateSettings({ agenticMode: newAgenticMode });
    }
  };

  const handleEnhancePrompt = async () => {
    const trimmed = input.trim();
    if (!trimmed || disabled || isEnhancing) return;

    setIsEnhancing(true);
    try {
      const response = await fetch('/api/prompt/enhance', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          prompt: trimmed,
          model: settings.model,
        }),
      });

      if (!response.ok) {
        console.error('Prompt enhancement failed with status:', response.status);
        return;
      }

      const data = await response.json();
      if (data.enhancedPrompt && typeof data.enhancedPrompt === 'string') {
        setInput(data.enhancedPrompt);
      }
    } catch (err) {
      console.error('Error enhancing prompt:', err);
    } finally {
      setIsEnhancing(false);
    }
  };

  const handleSummarize = async (file: FileAttachment) => {
    if (!file.text) return;

    setSummaryModal({
      visible: true,
      filename: file.filename,
      summary: '',
      loading: true,
      progress: 'Starting summarization...'
    });

    try {
      const response = await fetch('/api/summarize/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          text: file.text,
          filename: file.filename,
          model: settings.model
        })
      });

      if (!response.ok) {
        throw new Error('Failed to summarize');
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      let summary = '';

      while (reader) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));

              if (data.status === 'processing' || data.status === 'combining') {
                setSummaryModal(prev => ({ ...prev, progress: data.message }));
              } else if (data.status === 'chunk') {
                setSummaryModal(prev => ({
                  ...prev,
                  progress: `Processing section ${data.current}/${data.total}...`
                }));
              } else if (data.content) {
                summary += data.content;
                setSummaryModal(prev => ({
                  ...prev,
                  summary,
                  loading: false,
                  progress: undefined
                }));
              } else if (data.status === 'done') {
                setSummaryModal(prev => ({ ...prev, loading: false }));
              } else if (data.error) {
                throw new Error(data.error);
              }
            } catch (e) {
              // Ignore parse errors for incomplete chunks
            }
          }
        }
      }
    } catch (error) {
      console.error('Summarization error:', error);
      setSummaryModal(prev => ({
        ...prev,
        loading: false,
        summary: `Error: ${error instanceof Error ? error.message : 'Failed to summarize'}`
      }));
    }
  };

  const closeSummaryModal = () => {
    setSummaryModal({ visible: false, filename: '', summary: '', loading: false });
  };

  // Drag and drop handlers for the entire input area
  const handleDragEnter = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounterRef.current++;
    if (e.dataTransfer.items && e.dataTransfer.items.length > 0) {
      setIsDragOver(true);
    }
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounterRef.current--;
    if (dragCounterRef.current === 0) {
      setIsDragOver(false);
    }
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const handleDrop = useCallback(async (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
    dragCounterRef.current = 0;

    if (disabled || fileUploadRef.current?.isUploading()) return;

    const files = e.dataTransfer.files;
    if (files && files.length > 0) {
      await fileUploadRef.current?.processFiles(files);
    }
  }, [disabled]);

  return (
    <>
      <form
        className={`chat-input-container ${isDragOver ? 'drag-over' : ''}`}
        onSubmit={handleSubmit}
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
      >
        <div className="chat-input-wrapper">
          <FileUpload
            ref={fileUploadRef}
            onFilesProcessed={handleFilesProcessed}
            onSummarize={handleSummarize}
            disabled={disabled}
          />
          <button
            type="button"
            className={`web-search-toggle ${settings.webSearch ? 'active' : ''}`}
            onClick={toggleWebSearch}
            disabled={disabled || settings.agenticMode}
            title={settings.agenticMode ? t.webSearchManagedByAgent : (settings.webSearch ? t.webSearchEnabled : t.webSearchDisabled)}
          >
            <Globe size={20} />
          </button>
          <button
            type="button"
            className={`agentic-mode-toggle ${settings.agenticMode && settings.inferenceBackend !== 'vllm' ? 'active' : ''}`}
            onClick={toggleAgenticMode}
            disabled={disabled || settings.inferenceBackend === 'vllm'}
            title={settings.inferenceBackend === 'vllm' ? 'Agentic mode not available with vLLM' : (settings.agenticMode ? t.agenticModeEnabled : t.agenticModeDisabled)}
          >
            <Sparkles size={20} />
          </button>
          <button
            type="button"
            className={`prompt-enhance-button ${isEnhancing ? 'loading' : ''}`}
            onClick={handleEnhancePrompt}
            disabled={disabled || !input.trim() || isEnhancing}
            title={isEnhancing ? t.enhancingPrompt : t.enhancePrompt}
          >
            {isEnhancing ? <Loader2 size={20} className="spinning" /> : <Wand2 size={20} />}
          </button>
          <textarea
            ref={textareaRef}
            className="chat-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t.typeMessage}
            disabled={disabled}
            rows={1}
          />
          {isStreaming ? (
            <button
              type="button"
              className="stop-button"
              onClick={onStop}
              title={t.stopGeneration}
            >
              <Square size={16} fill="currentColor" />
            </button>
          ) : (
            <button
              type="submit"
              className="send-button"
              disabled={(!input.trim() && attachments.length === 0) || disabled}
              title={t.send}
            >
              <Send size={20} />
            </button>
          )}
        </div>

        {/* Drag and drop overlay */}
        {isDragOver && (
          <div className="drag-drop-overlay">
            <div className="drag-drop-content">
              <Upload size={48} />
              <span>{t.dropFilesHere}</span>
              <span className="drag-drop-hint">{t.imagesPdfsSupported}</span>
            </div>
          </div>
        )}
      </form>

      {/* Summary Modal */}
      {summaryModal.visible && (
        <div className="summary-modal-overlay" onClick={closeSummaryModal}>
          <div className="summary-modal" onClick={(e) => e.stopPropagation()}>
            <div className="summary-modal-header">
              <h3>📄 {t.summary}: {summaryModal.filename}</h3>
              <button className="summary-modal-close" onClick={closeSummaryModal}>
                <X size={20} />
              </button>
            </div>
            <div className="summary-modal-content">
              {summaryModal.loading && (
                <div className="summary-loading">
                  <Loader2 size={24} className="spinning" />
                  <span>{summaryModal.progress || t.generatingSummary}</span>
                </div>
              )}
              {summaryModal.summary && (
                <div className="summary-text">{summaryModal.summary}</div>
              )}
            </div>
            <div className="summary-modal-footer">
              <button
                className="summary-insert-btn"
                onClick={() => {
                  setInput(prev => prev + (prev ? '\n\n' : '') + `${t.summary} ${summaryModal.filename}:\n${summaryModal.summary}`);
                  closeSummaryModal();
                }}
                disabled={summaryModal.loading || !summaryModal.summary}
              >
                {t.insertIntoMessage}
              </button>
              <button
                className="summary-copy-btn"
                onClick={() => {
                  navigator.clipboard.writeText(summaryModal.summary);
                }}
                disabled={summaryModal.loading || !summaryModal.summary}
              >
                {t.copyToClipboard}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};

