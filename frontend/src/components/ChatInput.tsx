import React, { useState, useRef, useEffect } from 'react';
import { Send, Globe, Square } from 'lucide-react';
import { FileUpload, FileUploadRef } from './FileUpload';
import { FileAttachment } from '../types';
import { useChat } from '../contexts/ChatContext';

interface ChatInputProps {
  onSend: (message: string, attachments?: FileAttachment[]) => void;
  disabled?: boolean;
  conversationId?: string; // Track conversation changes
  isStreaming?: boolean;
  onStop?: () => void;
}

export const ChatInput: React.FC<ChatInputProps> = ({ onSend, disabled, conversationId, isStreaming, onStop }) => {
  const { settings, updateSettings } = useChat();
  const [input, setInput] = useState('');
  const [attachments, setAttachments] = useState<FileAttachment[]>([]);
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

  return (
    <form className="chat-input-container" onSubmit={handleSubmit}>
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
          title={settings.webSearch ? 'Web search enabled' : 'Web search disabled'}
        >
          <Globe size={20} />
        </button>
        <textarea
          ref={textareaRef}
          className="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Type your message... (Shift+Enter for new line)"
          disabled={disabled}
          rows={1}
        />
        {isStreaming ? (
          <button
            type="button"
            className="stop-button"
            onClick={onStop}
            title="Stop generation"
          >
            <Square size={16} fill="currentColor" />
          </button>
        ) : (
          <button
            type="submit"
            className="send-button"
            disabled={(!input.trim() && attachments.length === 0) || disabled}
          >
            <Send size={20} />
          </button>
        )}
      </div>
    </form>
  );
};

