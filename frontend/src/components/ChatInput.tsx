import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Send, Globe, Square, Loader2, Sparkles, Upload, Wand2, Brain } from 'lucide-react';
import { FileUpload, FileUploadRef } from './FileUpload';
import { FileAttachment } from '../types';
import { useChat } from '../contexts/ChatContext';
import { useTranslation } from '../i18n';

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
    updateSettings({ agenticMode: !settings.agenticMode });
  };

  const toggleReasoning = () => {
    updateSettings({ enableReasoning: !settings.enableReasoning }); // Default is true if undefined, but logic handles it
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

  const handlePaste = useCallback(async (e: React.ClipboardEvent) => {
    if (disabled || fileUploadRef.current?.isUploading()) return;

    const items = e.clipboardData.items;
    const files: File[] = [];
    
    for (let i = 0; i < items.length; i++) {
      if (items[i].kind === 'file') {
        const file = items[i].getAsFile();
        if (file) files.push(file);
      }
    }

    if (files.length > 0) {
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
            disabled={disabled}
          />
          <button
            type="button"
            className={`web-search-toggle ${settings.webSearch ? 'active' : ''}`}
            onClick={toggleWebSearch}
            disabled={disabled}
            title={settings.webSearch ? t.webSearchEnabled : t.webSearchDisabled}
          >
            <Globe size={20} />
          </button>
          <button
            type="button"
            className={`reasoning-toggle ${settings.enableReasoning !== false ? 'active' : ''}`}
            onClick={toggleReasoning}
            disabled={disabled}
            title={settings.enableReasoning !== false ? t.enabled : t.disabled}
          >
            <Brain size={20} />
          </button>
          <button
            type="button"
            className={`agentic-mode-toggle ${settings.agenticMode ? 'active' : ''}`}
            onClick={toggleAgenticMode}
            disabled={disabled}
            title={settings.agenticMode ? t.agenticModeEnabled : t.agenticModeDisabled}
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
            onPaste={handlePaste}
            placeholder={t.typeMessage}
            disabled={disabled}
            rows={1}
            dir="auto"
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
    </>
  );
};

