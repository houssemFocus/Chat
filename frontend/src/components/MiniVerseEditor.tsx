import React, { useState, useEffect, useRef, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useChat } from '../contexts/ChatContext';
import { useNotification } from '../contexts/NotificationContext';
import { useAuth } from '../contexts/AuthContext';
import { useTranslation } from '../i18n';
import { MiniVerse, MINIVERSE_DOMAIN_PRESETS, MiniVerseURL } from '../types';
import {
  Upload, FileText, Globe, Trash2, Plus, Play, Loader2,
  ChevronRight, RefreshCw, Check, ArrowLeft, Sparkles
} from 'lucide-react';
import { ThinkingBlock } from './ThinkingBlock';

interface MiniVerseEditorProps {
  editMiniVerse?: MiniVerse | null;
  onClose: () => void;
  onComplete: (miniVerseId: string) => void;
  onBlockingChange?: (isBlocking: boolean) => void;
}

type EditorStep = 'type' | 'content' | 'configure' | 'test';

export const MiniVerseEditor: React.FC<MiniVerseEditorProps> = ({
  editMiniVerse,
  onClose,
  onComplete,
  onBlockingChange,
}) => {
  const { createMiniVerse, updateMiniVerse, deleteMiniVerse, uploadDocument, deleteDocument, addUrl, deleteUrl, refreshUrl, selectMiniVerse, currentMiniVerse, enhancePrompt } = useMiniVerse();
  const { settings } = useChat();
  const { success, error } = useNotification();
  const { token } = useAuth();
  const { t } = useTranslation();

  // Get translated preset name and description
  const getPresetTranslation = (domain: string): { name: string; description: string } => {
    switch (domain) {
      case 'document_qa':
        return { name: t.documentQATitle, description: t.documentQADescription };
      case 'url_qa':
        return { name: t.urlQATitle, description: t.urlQADescription };
      case 'custom':
        return { name: t.customTitle, description: t.customDescription };
      default:
        return { name: domain, description: '' };
    }
  };

  // Current step
  const [currentStep, setCurrentStep] = useState<EditorStep>('type');

  // Notify parent about blocking status
  useEffect(() => {
    if (onBlockingChange) {
      // If we're not on the 'type' step or the 'test' step, we have selected a type or are editing
      // and thus we should block navigation.
      // We allow navigation in 'test' step because the creation is mostly done.
      onBlockingChange(currentStep !== 'type' && currentStep !== 'test');
    }

    return () => {
      // Unblock on unmount
      if (onBlockingChange) {
        onBlockingChange(false);
      }
    };
  }, [currentStep, onBlockingChange]);

  // Form state
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [domain, setDomain] = useState('');
  const [systemPrompt, setSystemPrompt] = useState('');
  const [icon, setIcon] = useState('🌐');
  const [color, setColor] = useState('#10a37f');
  const [enableWebSearch, setEnableWebSearch] = useState(false);

  // Content state
  const [newUrl, setNewUrl] = useState('');
  const [isAddingUrl, setIsAddingUrl] = useState(false);
  const [isUploading, setIsUploading] = useState(false);

  // Drag and drop state
  const [isDragging, setIsDragging] = useState(false);

  // Upload progress tracking
  const [uploadProgress, setUploadProgress] = useState<{
    isProcessing: boolean;
    currentFile: string;
    processedCount: number;
    totalCount: number;
    status: 'uploading' | 'indexing' | 'complete' | 'idle';
  }>({
    isProcessing: false,
    currentFile: '',
    processedCount: 0,
    totalCount: 0,
    status: 'idle'
  });

  // Test state
  const [testQuery, setTestQuery] = useState('');
  const [testResponse, setTestResponse] = useState('');
  const [testThinking, setTestThinking] = useState('');
  const [isTesting, setIsTesting] = useState(false);
  const [isEnhancingPrompt, setIsEnhancingPrompt] = useState(false);
  const [testRagInfo, setTestRagInfo] = useState<{ used: boolean; chunks: number } | null>(null);

  // Created miniverse ID (for creation flow - created early so content can be indexed)
  const [createdMiniVerseId, setCreatedMiniVerseId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const dropZoneRef = useRef<HTMLDivElement>(null);

  // Get active miniverse ID (either editing existing or newly created)
  const activeMiniVerseId = editMiniVerse?.id || createdMiniVerseId;

  // Get documents and URLs from appropriate source:
  // - When editing: prefer currentMiniVerse (fetched via selectMiniVerse with full data including documents/URLs)
  // - When creating: use currentMiniVerse (which gets updated after upload)
  // The key insight: editMiniVerse prop may not have documents/urls populated,
  // but after selectMiniVerse(editMiniVerse.id) is called, currentMiniVerse will have the full data
  const activeMiniVerse = (editMiniVerse && currentMiniVerse?.id === editMiniVerse.id)
    ? currentMiniVerse
    : (editMiniVerse || (createdMiniVerseId ? currentMiniVerse : null));
  const documents = activeMiniVerse?.documents || [];
  const urls: MiniVerseURL[] = activeMiniVerse?.urls || [];

  // Get current preset capabilities
  const currentPreset = MINIVERSE_DOMAIN_PRESETS.find(p => p.domain === domain);
  const capabilities = currentPreset?.capabilities || { documents: false, urls: false, webSearch: false, agentic: false };

  // Get translated hints based on domain
  const getTranslatedHints = (): { contentLabel: string; contentDescription: string; featureExplanation?: string } => {
    switch (domain) {
      case 'document_qa':
        return { contentLabel: t.documentQAContentLabel, contentDescription: t.documentQAContentDescription };
      case 'url_qa':
        return { contentLabel: t.urlQAContentLabel, contentDescription: t.urlQAContentDescription };
      case 'custom':
        return { contentLabel: t.customContentLabel, contentDescription: t.customContentDescription };
      default:
        return { contentLabel: t.customContentLabel, contentDescription: '' };
    }
  };
  const hints = getTranslatedHints();

  // Determine what features are available for this domain
  const showDocuments = capabilities.documents;
  const showUrls = capabilities.urls;
  const showWebSearchToggle = capabilities.webSearch;

  // Initialize form when editing or creating
  useEffect(() => {
    if (editMiniVerse) {
      setName(editMiniVerse.name);
      setDescription(editMiniVerse.description || '');
      setDomain(editMiniVerse.domain);
      setSystemPrompt(editMiniVerse.system_prompt || '');
      setIcon(editMiniVerse.icon);
      setColor(editMiniVerse.color);
      setEnableWebSearch(editMiniVerse.enable_web_search || false);
      setCurrentStep('content'); // Skip type selection when editing
      // Fetch full Mini Verse data including documents and URLs
      selectMiniVerse(editMiniVerse.id);
    } else {
      // Creating new Mini Verse - clear any previously selected Mini Verse
      // to prevent showing old documents in the content step
      selectMiniVerse(null);
      setCreatedMiniVerseId(null);
      setCurrentStep('type');
    }
  }, [editMiniVerse, selectMiniVerse]);

  // Handle cleanup when user closes/cancels the wizard without finishing
  const handleClose = useCallback(async () => {
    // If we created a temporary Mini Verse but user is canceling, clean it up
    if (createdMiniVerseId && !editMiniVerse) {
      try {
        await deleteMiniVerse(createdMiniVerseId);
        console.log('Cleaned up temporary Mini Verse:', createdMiniVerseId);
      } catch (err) {
        console.error('Failed to cleanup temporary Mini Verse:', err);
      }
    }
    onClose();
  }, [createdMiniVerseId, editMiniVerse, deleteMiniVerse, onClose]);

  // Handle type selection - creates Mini Verse immediately so content can be indexed
  const handleSelectType = async (preset: typeof MINIVERSE_DOMAIN_PRESETS[0]) => {
    setDomain(preset.domain);
    setName(preset.name);
    setDescription(preset.description);
    setSystemPrompt(preset.system_prompt);
    setIcon(preset.icon);
    setColor(preset.color);

    // Create Mini Verse as draft so files/URLs can be indexed for testing
    // Draft Mini Verses won't appear in the sidebar until user clicks "Finish"
    try {
      const id = await createMiniVerse({
        name: preset.name,
        description: preset.description,
        domain: preset.domain,
        system_prompt: preset.system_prompt,
        icon: preset.icon,
        color: preset.color,
        is_draft: true,  // Mark as draft until wizard is completed
      });
      if (id) {
        setCreatedMiniVerseId(id);
        // Select the new Mini Verse to update currentMiniVerse context
        await selectMiniVerse(id);
        setCurrentStep('content');
      }
    } catch (err) {
      error(t.failedToCreateMiniVerse);
    }
  };

  // Handle file upload - uploads directly to the active Mini Verse
  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0 || !activeMiniVerseId) return;
    await uploadFiles(Array.from(files));
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  // Upload files to the active Mini Verse
  const uploadFiles = async (files: File[]) => {
    if (files.length === 0 || !activeMiniVerseId) return;

    setIsUploading(true);
    setUploadProgress({
      isProcessing: true,
      currentFile: '',
      processedCount: 0,
      totalCount: files.length,
      status: 'uploading'
    });

    try {
      let processedCount = 0;
      for (const file of files) {
        setUploadProgress(prev => ({
          ...prev,
          currentFile: file.name,
          status: 'uploading'
        }));

        await uploadDocument(activeMiniVerseId, file);

        processedCount++;
        setUploadProgress(prev => ({
          ...prev,
          processedCount,
          status: 'indexing'
        }));
      }

      setUploadProgress(prev => ({
        ...prev,
        status: 'complete'
      }));

      success(`${files.length} ${t.filesUploaded}`);
      // Refresh miniverse to get updated documents
      await selectMiniVerse(activeMiniVerseId);

      // Reset progress after delay
      setTimeout(() => {
        setUploadProgress({
          isProcessing: false,
          currentFile: '',
          processedCount: 0,
          totalCount: 0,
          status: 'idle'
        });
      }, 1500);
    } catch (err) {
      error(t.failedToUploadFiles);
      setUploadProgress({
        isProcessing: false,
        currentFile: '',
        processedCount: 0,
        totalCount: 0,
        status: 'idle'
      });
    } finally {
      setIsUploading(false);
    }
  };

  // Drag and drop handlers
  const handleDragEnter = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    // Only set dragging to false if we're leaving the drop zone entirely
    const rect = dropZoneRef.current?.getBoundingClientRect();
    if (rect) {
      const { clientX, clientY } = e;
      if (clientX < rect.left || clientX > rect.right || clientY < rect.top || clientY > rect.bottom) {
        setIsDragging(false);
      }
    }
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const handleDrop = useCallback(async (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    const files = Array.from(e.dataTransfer.files).filter(file => {
      const ext = file.name.split('.').pop()?.toLowerCase();
      return ['pdf', 'txt', 'md', 'doc', 'docx'].includes(ext || '');
    });

    if (files.length > 0) {
      await uploadFiles(files);
    } else {
      error(t.uploadSupportedTypes);
    }
  }, [activeMiniVerseId, uploadFiles, error]);

  // Handle adding URL - adds directly to the active Mini Verse
  const handleAddUrl = async () => {
    if (!newUrl.trim() || !activeMiniVerseId) return;
    setIsAddingUrl(true);
    try {
      await addUrl(activeMiniVerseId, newUrl.trim());
      setNewUrl('');
      success(t.urlAdded);
      await selectMiniVerse(activeMiniVerseId);
    } catch (err) {
      error(t.failedToAddUrl);
    } finally {
      setIsAddingUrl(false);
    }
  };

  // Delete document from the active Mini Verse
  const handleDeleteDocument = async (docId: string) => {
    if (!activeMiniVerseId) return;
    await deleteDocument(activeMiniVerseId, docId);
    await selectMiniVerse(activeMiniVerseId);
  };

  // Delete URL from the active Mini Verse
  const handleDeleteUrl = async (urlId: number) => {
    if (!activeMiniVerseId) return;
    await deleteUrl(activeMiniVerseId, urlId);
    await selectMiniVerse(activeMiniVerseId);
  };

  const handleTest = async () => {
    if (!testQuery.trim()) return;
    setIsTesting(true);
    setTestResponse('');
    setTestThinking('');
    setTestRagInfo(null);

    try {
      const response = await fetch('/api/miniverses/test/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        credentials: 'include',
        body: JSON.stringify({
          name, domain, system_prompt: systemPrompt,
          enable_web_search: enableWebSearch,
          test_query: testQuery,
          miniverse_id: activeMiniVerseId,
        }),
      });

      if (!response.ok) {
        throw new Error('Test request failed');
      }

      const reader = response.body?.getReader();
      if (!reader) throw new Error('No reader available');

      const decoder = new TextDecoder();

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));

              // Handle RAG info
              if (data.ragInfo) {
                setTestRagInfo({
                  used: data.ragInfo.used || false,
                  chunks: data.ragInfo.chunks || 0
                });
              }

              // Handle thinking content
              if (data.thinking) {
                setTestThinking(prev => prev + data.thinking);
              }

              // Handle regular content
              if (data.content) {
                setTestResponse(prev => prev + data.content);
              }
            } catch { }
          }
        }
      }
    } catch (err) {
      console.error('Test error:', err);
      error(t.testFailed || 'Test failed');
    } finally {
      setIsTesting(false);
    }
  };

  // Enhance the system prompt using AI
  const handleEnhanceSystemPrompt = async () => {
    if (!systemPrompt.trim() || isEnhancingPrompt) return;

    const miniVerseId = activeMiniVerseId;
    if (!miniVerseId) {
      // For new Mini Verses without an ID yet, use the generic enhance endpoint
      setIsEnhancingPrompt(true);
      try {
        const response = await fetch('/api/prompt/enhance', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'include',
          body: JSON.stringify({ prompt: systemPrompt }),
        });
        if (response.ok) {
          const data = await response.json();
          if (data.enhancedPrompt) {
            setSystemPrompt(data.enhancedPrompt);
          }
        }
      } catch (err) {
        console.error('Error enhancing prompt:', err);
      } finally {
        setIsEnhancingPrompt(false);
      }
      return;
    }

    setIsEnhancingPrompt(true);
    try {
      const enhanced = await enhancePrompt(miniVerseId, systemPrompt, settings.model);
      if (enhanced) {
        setSystemPrompt(enhanced);
      }
    } catch (err) {
      console.error('Error enhancing prompt:', err);
    } finally {
      setIsEnhancingPrompt(false);
    }
  };

  // Handle save/finish - updates the Mini Verse with final settings
  const handleSave = async () => {
    if (!name.trim()) {
      error(t.nameIsRequired);
      return;
    }
    if (!activeMiniVerseId) {
      error(t.noMiniVerseToSave);
      return;
    }
    setIsLoading(true);
    try {
      // Include is_draft: false to publish the Mini Verse (make it visible in sidebar)
      // This is only relevant for new Mini Verses; editing existing ones won't change draft status
      const data = {
        name,
        description,
        domain,
        system_prompt: systemPrompt,
        icon,
        color,
        enable_web_search: enableWebSearch,
        is_draft: false,  // Publish the Mini Verse when user clicks Finish
      };

      // Update the Mini Verse with final settings
      const updated = await updateMiniVerse(activeMiniVerseId, data);
      if (updated) {
        success(editMiniVerse ? t.miniVerseUpdated : t.miniVerseCreated);
        onComplete(activeMiniVerseId);
      } else {
        error(t.failedToUpdateMiniVerse);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const steps: { id: EditorStep; label: string }[] = [
    { id: 'type', label: t.typeStep },
    { id: 'content', label: t.contentStep },
    { id: 'configure', label: t.configureStep },
    { id: 'test', label: t.testStep },
  ];

  const currentStepIndex = steps.findIndex(s => s.id === currentStep);

  return (
    <div className="miniverse-editor">
      <div className="editor-header">
        <button type="button" className="back-button" onClick={handleClose}>
          <ArrowLeft size={20} /> {t.back}
        </button>
        <h1>{editMiniVerse ? t.editMiniVerse : t.createMiniVerseTitle}</h1>
        <div className="header-spacer" />
      </div>

      {/* Step indicators */}
      <div className="editor-steps">
        {steps.map((step, idx) => (
          <div
            key={step.id}
            className={`step-indicator ${currentStep === step.id ? 'active' : ''} ${idx < currentStepIndex ? 'completed' : ''}`}
            onClick={() => idx <= currentStepIndex && setCurrentStep(step.id)}
          >
            <span className="step-number">{idx < currentStepIndex ? <Check size={14} /> : idx + 1}</span>
            <span className="step-label">{step.label}</span>
          </div>
        ))}
      </div>

      <div className="editor-content">
        {/* Type Selection */}
        {currentStep === 'type' && (
          <div className="step-content type-step">
            <h2>{t.whatTypeMiniVerse}</h2>
            <div className="type-grid">
              {MINIVERSE_DOMAIN_PRESETS.map(preset => {
                const presetText = getPresetTranslation(preset.domain);
                return (
                  <button
                    key={preset.domain}
                    type="button"
                    className="type-card"
                    onClick={() => handleSelectType(preset)}
                    style={{ '--preset-color': preset.color } as React.CSSProperties}
                  >
                    <span className="type-icon">{preset.icon}</span>
                    <span className="type-name">{presetText.name}</span>
                    <span className="type-desc">{presetText.description}</span>
                    <div className="type-capabilities">
                      {preset.capabilities.documents && <span className="capability-badge">📄 {t.docCapabilityDocs}</span>}
                      {preset.capabilities.urls && <span className="capability-badge">🔗 {t.docCapabilityUrls}</span>}
                      {preset.capabilities.webSearch && <span className="capability-badge">🌐 {t.docCapabilityWeb}</span>}
                      {preset.capabilities.agentic && <span className="capability-badge">🤖 {t.docCapabilityAgentic}</span>}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Content Step */}
        {currentStep === 'content' && (
          <div className="step-content content-step">
            <h2>{hints.contentLabel}</h2>
            <p className="step-description">{hints.contentDescription}</p>

            <div className="content-sections">
              {/* Documents - only shown if domain supports documents */}
              {showDocuments && (
                <div
                  ref={dropZoneRef}
                  className={`content-section drop-zone ${isDragging ? 'dragging' : ''}`}
                  onDragEnter={handleDragEnter}
                  onDragLeave={handleDragLeave}
                  onDragOver={handleDragOver}
                  onDrop={handleDrop}
                >
                  <div className="section-header">
                    <h3><FileText size={18} /> {t.documentsSection}</h3>
                    <input type="file" ref={fileInputRef} onChange={handleFileUpload} style={{ display: 'none' }} accept=".pdf,.txt,.md,.doc,.docx" multiple />
                    <button type="button" className="upload-btn" onClick={() => fileInputRef.current?.click()} disabled={isUploading}>
                      {isUploading ? <Loader2 size={16} className="spinning" /> : <Upload size={16} />} {t.upload}
                    </button>
                  </div>

                  {/* Drag overlay */}
                  {isDragging && (
                    <div className="drag-overlay">
                      <Upload size={32} />
                      <span>{t.dropFilesHereMiniVerse}</span>
                    </div>
                  )}

                  {/* Documents list */}
                  <div className="items-list">
                    {documents.map(doc => (
                      <div key={doc.doc_id} className="content-item">
                        <FileText size={16} />
                        <span className="item-name">{doc.filename}</span>
                        <span className="item-meta">{doc.chunk_count} {t.chunks}</span>
                        <button type="button" className="delete-btn" onClick={() => handleDeleteDocument(doc.doc_id)}><Trash2 size={14} /></button>
                      </div>
                    ))}
                    {documents.length === 0 && !isDragging && (
                      <div className="empty-state drop-hint">
                        <Upload size={24} className="drop-icon" />
                        <span>{t.dragDropOrClickUpload}</span>
                        <span className="file-types">{t.supportsFileTypes}</span>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* URLs - only shown if domain supports URLs */}
              {showUrls && (
                <div className="content-section">
                  <div className="section-header">
                    <h3><Globe size={18} /> {t.urlsSection}</h3>
                  </div>
                  <div className="url-add-row">
                    <input
                      type="url"
                      value={newUrl}
                      onChange={e => setNewUrl(e.target.value)}
                      placeholder="https://example.com/page"
                      onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); handleAddUrl(); } }}
                    />
                    <button type="button" onClick={handleAddUrl} disabled={isAddingUrl || !newUrl.trim() || !activeMiniVerseId}>
                      {isAddingUrl ? <Loader2 size={16} className="spinning" /> : <Plus size={16} />}
                    </button>
                  </div>
                  <div className="items-list">
                    {urls.map((url: MiniVerseURL) => (
                      <div key={url.id} className="content-item">
                        <Globe size={16} />
                        <span className="item-name">{url.title || url.url}</span>
                        <span className={`item-status ${url.status}`}>{url.status}</span>
                        <button type="button" className="refresh-btn" onClick={() => activeMiniVerseId && refreshUrl(activeMiniVerseId, url.id)}><RefreshCw size={14} /></button>
                        <button type="button" className="delete-btn" onClick={() => handleDeleteUrl(url.id)}><Trash2 size={14} /></button>
                      </div>
                    ))}
                    {urls.length === 0 && <div className="empty-state">{t.noUrlsAddedYet}</div>}
                  </div>
                </div>
              )}
            </div>

            {/* Show capability notice when not all features are available */}
            {(!showDocuments || !showUrls) && hints.featureExplanation && (
              <div className="capability-notice">
                <span className="notice-icon">ℹ️</span>
                <span className="notice-text">{hints.featureExplanation}</span>
              </div>
            )}
          </div>
        )}

        {/* Configure Step */}
        {currentStep === 'configure' && (
          <div className="step-content configure-step">
            <h2>{t.configureYourMiniVerse}</h2>
            <p className="step-description">{t.customizeSettings}</p>

            <div className="config-form">
              {/* Basic Info Section */}
              <div className="config-card">
                <div className="config-card-header">
                  <span className="config-card-icon">📝</span>
                  <h3>{t.basicInformation}</h3>
                </div>
                <div className="config-card-content">
                  <div className="form-grid">
                    <div className="form-field">
                      <label>{t.name}</label>
                      <input type="text" value={name} onChange={e => setName(e.target.value)} placeholder={t.miniVerseName} />
                    </div>
                    <div className="form-field icon-color-row">
                      <div className="form-field small">
                        <label>{t.icon}</label>
                        <input type="text" value={icon} onChange={e => setIcon(e.target.value)} maxLength={2} className="icon-input" />
                      </div>
                      <div className="form-field small">
                        <label>{t.color}</label>
                        <div className="color-input-wrapper">
                          <input type="color" value={color} onChange={e => setColor(e.target.value)} />
                          <span className="color-value">{color}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                  <div className="form-field">
                    <label>{t.description}</label>
                    <input type="text" value={description} onChange={e => setDescription(e.target.value)} placeholder={t.briefDescription} />
                  </div>
                </div>
              </div>

              {/* System Prompt Section */}
              <div className="config-card">
                <div className="config-card-header">
                  <span className="config-card-icon">🤖</span>
                  <h3>{t.systemPrompt}</h3>
                  <span className="config-card-hint">{t.defineAiBehavior}</span>
                </div>
                <div className="config-card-content">
                  <div className="form-field">
                    <textarea
                      value={systemPrompt}
                      onChange={e => setSystemPrompt(e.target.value)}
                      placeholder={t.youAreHelpfulAssistant}
                      rows={6}
                      className="system-prompt-textarea"
                    />
                    <button
                      type="button"
                      className="enhance-prompt-button"
                      onClick={handleEnhanceSystemPrompt}
                      disabled={isEnhancingPrompt || !systemPrompt.trim()}
                      title={t.enhancePromptTooltip}
                    >
                      {isEnhancingPrompt ? (
                        <><Loader2 size={14} className="spinning" /> {t.enhancing}</>
                      ) : (
                        <><Sparkles size={14} /> {t.enhancePromptButton}</>
                      )}
                    </button>
                  </div>
                </div>
              </div>

              {/* Features Section */}
              <div className="config-card">
                <div className="config-card-header">
                  <span className="config-card-icon">⚙️</span>
                  <h3>{t.features}</h3>
                </div>
                <div className="config-card-content">
                  {showWebSearchToggle ? (
                    <label className="feature-toggle">
                      <div className="toggle-content">
                        <Globe size={18} />
                        <div className="toggle-text">
                          <span className="toggle-label">{t.webSearchFeature}</span>
                          <span className="toggle-hint">{t.allowAiWebSearch}</span>
                        </div>
                      </div>
                      <input type="checkbox" checked={enableWebSearch} onChange={e => setEnableWebSearch(e.target.checked)} />
                      <span className="toggle-switch"></span>
                    </label>
                  ) : (
                    <div className="feature-unavailable-notice">
                      <span className="notice-icon">ℹ️</span>
                      <span className="notice-text">
                        {hints.featureExplanation || t.webSearchCustomModeOnly}
                      </span>
                    </div>
                  )}
                </div>
              </div>

              {/* Documents Section - only shown if domain supports documents */}
              {showDocuments && (
                <div className="config-card">
                  <div className="config-card-header">
                    <span className="config-card-icon">📄</span>
                    <h3>{t.documentsSection}</h3>
                    <span className="config-card-hint">{t.addMoreDocsToKnowledge}</span>
                  </div>
                  <div className="config-card-content">
                    <div
                      ref={dropZoneRef}
                      className={`config-drop-zone ${isDragging ? 'dragging' : ''}`}
                      onDragEnter={handleDragEnter}
                      onDragLeave={handleDragLeave}
                      onDragOver={handleDragOver}
                      onDrop={handleDrop}
                    >
                      <div className="drop-zone-header">
                        <input type="file" ref={fileInputRef} onChange={handleFileUpload} style={{ display: 'none' }} accept=".pdf,.txt,.md,.doc,.docx" multiple />
                        <button type="button" className="upload-btn" onClick={() => fileInputRef.current?.click()} disabled={isUploading || !activeMiniVerseId}>
                          {isUploading ? <Loader2 size={16} className="spinning" /> : <Upload size={16} />} {t.uploadButton}
                        </button>
                      </div>
                      <div className="drop-zone-content">
                        <Upload size={24} className="drop-icon" />
                        <span>{t.dropFilesHereMiniVerse}</span>
                        <span className="drop-hint">{t.supportedFileTypes}</span>
                      </div>
                    </div>
                    <div className="items-list config-items-list">
                      {documents.map((doc) => (
                        <div key={doc.doc_id} className="content-item">
                          <FileText size={16} />
                          <span className="item-name">{doc.filename}</span>
                          <span className="item-meta">{doc.chunk_count} {t.chunks}</span>
                          <button type="button" className="delete-btn" onClick={() => handleDeleteDocument(doc.doc_id)}>
                            <Trash2 size={14} />
                          </button>
                        </div>
                      ))}
                      {documents.length === 0 && <div className="empty-state">{t.noDocsUploadedYet}</div>}
                    </div>
                  </div>
                </div>
              )}

              {/* URLs Section - only shown if domain supports URLs */}
              {showUrls && (
                <div className="config-card">
                  <div className="config-card-header">
                    <span className="config-card-icon">🔗</span>
                    <h3>{t.urlsSection}</h3>
                    <span className="config-card-hint">{t.addMoreUrlsToKnowledge}</span>
                  </div>
                  <div className="config-card-content">
                    <div className="url-add-row config-url-row">
                      <input
                        type="url"
                        value={newUrl}
                        onChange={e => setNewUrl(e.target.value)}
                        placeholder="https://example.com/page"
                        onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); handleAddUrl(); } }}
                      />
                      <button type="button" onClick={handleAddUrl} disabled={isAddingUrl || !newUrl.trim() || !activeMiniVerseId}>
                        {isAddingUrl ? <Loader2 size={16} className="spinning" /> : <Plus size={16} />} {t.addButton}
                      </button>
                    </div>
                    <div className="items-list config-items-list">
                      {urls.map((url: MiniVerseURL) => (
                        <div key={url.id} className="content-item">
                          <Globe size={16} />
                          <span className="item-name">{url.title || url.url}</span>
                          <span className={`item-status ${url.status}`}>{url.status}</span>
                          <button type="button" className="refresh-btn" onClick={() => activeMiniVerseId && refreshUrl(activeMiniVerseId, url.id)}>
                            <RefreshCw size={14} />
                          </button>
                          <button type="button" className="delete-btn" onClick={() => handleDeleteUrl(url.id)}>
                            <Trash2 size={14} />
                          </button>
                        </div>
                      ))}
                      {urls.length === 0 && <div className="empty-state">{t.noUrlsAddedYet}</div>}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Test Step */}
        {currentStep === 'test' && (
          <div className="step-content test-step">
            <h2>{t.testYourMiniVerse}</h2>
            <div className="test-layout">
              {/* Left: Prompt */}
              <div className="test-panel prompt-panel">
                <h3>{t.systemPrompt}</h3>
                <textarea
                  value={systemPrompt}
                  onChange={e => setSystemPrompt(e.target.value)}
                  placeholder={t.systemPrompt}
                />
              </div>

              {/* Right: Test */}
              <div className="test-panel test-panel-right">
                <h3>{t.tryItOut}</h3>
                <div className="test-input-row">
                  <input
                    type="text"
                    value={testQuery}
                    onChange={e => setTestQuery(e.target.value)}
                    placeholder={t.askAQuestion}
                    onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); handleTest(); } }}
                  />
                  <button type="button" onClick={handleTest} disabled={isTesting || !testQuery.trim()}>
                    {isTesting ? <Loader2 size={16} className="spinning" /> : <Play size={16} />}
                  </button>
                </div>

                {(testResponse || testThinking) && (
                  <div className="test-response">
                    <div className="response-header">
                      {testRagInfo && (
                        <span className={`rag-badge ${testRagInfo.used ? 'active' : ''}`}>
                          {testRagInfo.used ? `📚 ${testRagInfo.chunks} ${t.chunks}` : `⚠️ ${t.noContext}`}
                        </span>
                      )}
                    </div>
                    {testThinking && (
                      <ThinkingBlock thinking={testThinking} />
                    )}
                    <div className="response-content message-text">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {testResponse}
                      </ReactMarkdown>
                    </div>
                  </div>
                )}

                {isTesting && !testResponse && !testThinking && (
                  <div className="test-typing-indicator">
                    <div className="typing-dots">
                      <span></span>
                      <span></span>
                      <span></span>
                    </div>
                    <span className="typing-text">{t.generatingResponse}</span>
                  </div>
                )}

                {!testResponse && !isTesting && (
                  <div className="test-placeholder">
                    <p>💡 {t.testPlaceholder}</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Upload Progress Indicator */}
      {uploadProgress.isProcessing && (
        <div className="upload-progress-overlay">
          <div className="upload-progress-card">
            <div className="upload-progress-header">
              <Loader2 size={24} className="spinning" />
              <h4>
                {uploadProgress.status === 'uploading' && 'Uploading Documents...'}
                {uploadProgress.status === 'indexing' && 'Processing & Indexing...'}
                {uploadProgress.status === 'complete' && '✓ Complete!'}
              </h4>
            </div>

            <div className="upload-progress-body">
              <div className="upload-current-file">
                <FileText size={16} />
                <span className="file-name">{uploadProgress.currentFile}</span>
              </div>

              <div className="upload-progress-bar">
                <div
                  className="upload-progress-fill"
                  style={{
                    width: `${(uploadProgress.processedCount / uploadProgress.totalCount) * 100}%`
                  }}
                />
              </div>

              <div className="upload-progress-stats">
                <span>{uploadProgress.processedCount} of {uploadProgress.totalCount} items processed</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Footer with navigation */}
      <div className="editor-footer">
        {currentStep !== 'type' && (
          <button type="button" className="nav-btn prev" onClick={() => setCurrentStep(steps[currentStepIndex - 1]?.id || 'type')}>
            {t.back}
          </button>
        )}
        <div className="footer-spacer" />
        {currentStep !== 'type' && currentStep !== 'test' && (
          <button type="button" className="nav-btn next" onClick={() => setCurrentStep(steps[currentStepIndex + 1]?.id || 'test')}>
            {t.next} <ChevronRight size={16} />
          </button>
        )}
        {currentStep === 'test' && (
          <button type="button" className="nav-btn finish" onClick={handleSave} disabled={isLoading || uploadProgress.isProcessing}>
            {isLoading ? <Loader2 size={16} className="spinning" /> : <Check size={16} />}
            {editMiniVerse ? t.saveChanges : t.finish}
          </button>
        )}
      </div>
    </div>
  );
};

