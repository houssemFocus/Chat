import React, { useState, useEffect, useRef } from 'react';
import { X, Upload, Trash2, FileText, Loader2, Link, Globe, RefreshCw, ChevronRight, ChevronLeft, Play, Check, Plus } from 'lucide-react';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useChat } from '../contexts/ChatContext';
import { useNotification } from '../contexts/NotificationContext';
import { MiniVerse, MINIVERSE_DOMAIN_PRESETS, MiniVerseURL } from '../types';

interface MiniVerseSettingsProps {
  isOpen: boolean;
  onClose: () => void;
  editMiniVerse?: MiniVerse | null;
}

// Wizard steps - all possible steps across different flows
type WizardStep = 'preset' | 'upload' | 'add_url' | 'details' | 'knowledge' | 'test';

export const MiniVerseSettings: React.FC<MiniVerseSettingsProps> = ({
  isOpen,
  onClose,
  editMiniVerse,
}) => {
  const { createMiniVerse, updateMiniVerse, uploadDocument, deleteDocument, addUrl, deleteUrl, refreshUrl, selectMiniVerse, testConfig, currentMiniVerse } = useMiniVerse();
  const { settings } = useChat();
  const { success, error } = useNotification();

  // Wizard state
  const [currentStep, setCurrentStep] = useState<WizardStep>('preset');

  // Form state
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [domain, setDomain] = useState('');
  const [systemPrompt, setSystemPrompt] = useState('');
  const [icon, setIcon] = useState('🌐');
  const [color, setColor] = useState('#10a37f');
  const [enableWebSearch, setEnableWebSearch] = useState(false);
  const [enableAgentic, setEnableAgentic] = useState(false);

  // URL state
  const [newUrl, setNewUrl] = useState('');
  const [isAddingUrl, setIsAddingUrl] = useState(false);

  // Test state
  const [testQuery, setTestQuery] = useState('');
  const [testResponse, setTestResponse] = useState('');
  const [isTesting, setIsTesting] = useState(false);

  // Created miniverse (for quick create flow)
  const [createdMiniVerseId, setCreatedMiniVerseId] = useState<string | null>(null);

  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editMiniVerse) {
      setName(editMiniVerse.name);
      setDescription(editMiniVerse.description || '');
      setDomain(editMiniVerse.domain);
      setSystemPrompt(editMiniVerse.system_prompt || '');
      setIcon(editMiniVerse.icon);
      setColor(editMiniVerse.color);
      setEnableWebSearch(editMiniVerse.enable_web_search || false);
      setEnableAgentic(editMiniVerse.enable_agentic || false);
      setCurrentStep('details'); // Skip preset selection when editing
    } else {
      resetForm();
      setCurrentStep('preset');
    }
  }, [editMiniVerse, isOpen]);

  const resetForm = () => {
    setName('');
    setDescription('');
    setDomain('');
    setSystemPrompt('');
    setIcon('🌐');
    setColor('#10a37f');
    setEnableWebSearch(false);
    setEnableAgentic(false);
    setTestQuery('');
    setTestResponse('');
    setCreatedMiniVerseId(null);
    setNewUrl('');
  };

  const handlePresetChange = (presetDomain: string) => {
    const preset = MINIVERSE_DOMAIN_PRESETS.find(p => p.domain === presetDomain);
    if (preset) {
      setDomain(preset.domain);
      setName(''); // Will be set by document/URL name
      setDescription(preset.description);
      setIcon(preset.icon);
      setColor(preset.color);
      setSystemPrompt(preset.system_prompt);
      setEnableWebSearch(false);
      setEnableAgentic(false);

      // Navigate to the appropriate next step based on domain
      if (presetDomain === 'document_qa') {
        setCurrentStep('upload');
      } else if (presetDomain === 'url_qa') {
        setCurrentStep('add_url');
      } else {
        setCurrentStep('details');
      }
    }
  };

  // Determine what features are available for each domain
  const showDocuments = ['document_qa', 'custom'].includes(domain);
  const showUrls = ['url_qa', 'custom'].includes(domain);
  const showFeatureToggles = domain === 'custom';

  // Get the current miniverse for editing or quick-created one
  const activeMiniVerseId = editMiniVerse?.id || createdMiniVerseId;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      error('Name is required');
      return;
    }

    setIsLoading(true);
    try {
      const data = {
        name, description, domain, system_prompt: systemPrompt, icon, color,
        enable_web_search: enableWebSearch, enable_agentic: enableAgentic
      };

      if (editMiniVerse) {
        const updated = await updateMiniVerse(editMiniVerse.id, data);
        if (updated) {
          success('Mini Verse updated');
          onClose();
        } else {
          error('Failed to update Mini Verse');
        }
      } else if (createdMiniVerseId) {
        // Update the quick-created miniverse with final settings
        const updated = await updateMiniVerse(createdMiniVerseId, data);
        if (updated) {
          success('Mini Verse created');
          await selectMiniVerse(createdMiniVerseId);
          onClose();
        } else {
          error('Failed to save Mini Verse');
        }
      } else {
        const id = await createMiniVerse(data);
        if (id) {
          success('Mini Verse created');
          await selectMiniVerse(id);
          onClose();
        } else {
          error('Failed to create Mini Verse');
        }
      }
    } finally {
      setIsLoading(false);
    }
  };

  // Quick create: Upload documents and auto-create miniverse on first upload
  const handleQuickDocumentUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    setIsUploading(true);

    try {
      let mvId = createdMiniVerseId;

      // If no miniverse exists yet, create one with the first file's name
      if (!mvId) {
        const firstFile = files[0];
        const fileName = firstFile.name.replace(/\.[^/.]+$/, '');
        const preset = MINIVERSE_DOMAIN_PRESETS.find(p => p.domain === 'document_qa');
        const mvData = {
          name: fileName,
          description: `Knowledge base for documents`,
          domain: 'document_qa',
          system_prompt: preset?.system_prompt || '',
          icon: '📄',
          color: '#6366f1',
          enable_web_search: false,
          enable_agentic: false
        };

        mvId = await createMiniVerse(mvData);
        if (!mvId) {
          error('Failed to create Mini Verse');
          return;
        }

        setCreatedMiniVerseId(mvId);
        setName(fileName);
        setDescription(`Knowledge base for documents`);
        setSystemPrompt(preset?.system_prompt || '');
        setIcon('📄');
        setColor('#6366f1');
      }

      // Upload all files
      let successCount = 0;
      for (const file of Array.from(files)) {
        const uploaded = await uploadDocument(mvId, file, settings.model);
        if (uploaded) {
          successCount++;
        }
      }

      if (successCount > 0) {
        success(`${successCount} document${successCount > 1 ? 's' : ''} uploaded`);
        // Refresh miniverse data to show the documents
        await selectMiniVerse(mvId);
      } else {
        error('Failed to upload documents');
      }
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  // Quick create: Add URL and auto-create miniverse on first URL
  const handleQuickAddUrl = async () => {
    if (!newUrl.trim()) return;

    try {
      new URL(newUrl);
    } catch {
      error('Please enter a valid URL');
      return;
    }

    setIsAddingUrl(true);

    try {
      let mvId = createdMiniVerseId;

      // If no miniverse exists yet, create one
      if (!mvId) {
        const urlObj = new URL(newUrl);
        const urlName = urlObj.hostname.replace('www.', '');

        const preset = MINIVERSE_DOMAIN_PRESETS.find(p => p.domain === 'url_qa');
        const mvData = {
          name: urlName,
          description: `Knowledge base for websites`,
          domain: 'url_qa',
          system_prompt: preset?.system_prompt || '',
          icon: '🔗',
          color: '#10b981',
          enable_web_search: false,
          enable_agentic: false
        };

        mvId = await createMiniVerse(mvData);
        if (!mvId) {
          error('Failed to create Mini Verse');
          return;
        }

        setCreatedMiniVerseId(mvId);
        setName(urlName);
        setDescription(`Knowledge base for websites`);
        setSystemPrompt(preset?.system_prompt || '');
        setIcon('🔗');
        setColor('#10b981');
      }

      // Add the URL
      const result = await addUrl(mvId, newUrl);
      if (result) {
        success('URL indexed successfully');
        // Refresh miniverse data to show the URLs
        await selectMiniVerse(mvId);
      } else {
        error('Failed to index URL');
      }
    } finally {
      setIsAddingUrl(false);
      setNewUrl('');
    }
  };

  // Standard file upload for editing existing miniverse
  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeMiniVerseId) return;

    setIsUploading(true);
    try {
      const uploaded = await uploadDocument(activeMiniVerseId, file, settings.model);
      if (uploaded) {
        success(`Document "${file.name}" uploaded`);
      } else {
        error('Failed to upload document');
      }
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleDeleteDocument = async (docId: string) => {
    if (!activeMiniVerseId) return;
    const deleted = await deleteDocument(activeMiniVerseId, docId);
    if (deleted) {
      success('Document deleted');
    } else {
      error('Failed to delete document');
    }
  };

  // URL Management for editing existing miniverse
  const handleAddUrl = async () => {
    if (!newUrl.trim() || !activeMiniVerseId) return;

    try {
      new URL(newUrl);
    } catch {
      error('Please enter a valid URL');
      return;
    }

    setIsAddingUrl(true);
    try {
      const result = await addUrl(activeMiniVerseId, newUrl);
      if (result) {
        success('URL added and indexed');
        setNewUrl('');
      } else {
        error('Failed to add URL');
      }
    } finally {
      setIsAddingUrl(false);
    }
  };

  const handleDeleteUrl = async (urlId: number) => {
    if (!activeMiniVerseId) return;
    const deleted = await deleteUrl(activeMiniVerseId, urlId);
    if (deleted) {
      success('URL removed');
    } else {
      error('Failed to remove URL');
    }
  };

  const handleRefreshUrl = async (urlId: number) => {
    if (!activeMiniVerseId) return;
    const refreshed = await refreshUrl(activeMiniVerseId, urlId);
    if (refreshed) {
      success('URL content refreshed');
    } else {
      error('Failed to refresh URL');
    }
  };

  // Test configuration
  const handleTest = async () => {
    if (!testQuery.trim()) {
      error('Please enter a test question');
      return;
    }

    setIsTesting(true);
    setTestResponse('');
    try {
      const result = await testConfig({
        name, domain, system_prompt: systemPrompt,
        enable_web_search: enableWebSearch,
        test_query: testQuery,
      });
      if (result?.success) {
        setTestResponse(result.response);
      } else {
        error('Test failed');
      }
    } finally {
      setIsTesting(false);
    }
  };

  // Wizard navigation - different steps based on domain
  const getSteps = (): WizardStep[] => {
    if (editMiniVerse) {
      return ['details', 'knowledge', 'test'];
    }
    // Document QA: preset → upload → details → test
    if (domain === 'document_qa') return ['preset', 'upload', 'details', 'test'];
    // URL QA: preset → add_url → details → test
    if (domain === 'url_qa') return ['preset', 'add_url', 'details', 'test'];
    // Custom has full wizard with knowledge step
    return ['preset', 'details', 'knowledge', 'test'];
  };

  const steps = getSteps();
  const currentStepIndex = steps.indexOf(currentStep);
  const canGoNext = currentStepIndex < steps.length - 1;
  const canGoPrev = currentStepIndex > 0;

  const goNext = async () => {
    if (currentStep === 'preset' && !domain) {
      error('Please select a preset');
      return;
    }
    if (currentStep === 'details' && !name.trim()) {
      error('Name is required');
      return;
    }
    // For Custom domain, create the miniverse when moving to knowledge step
    if (currentStep === 'details' && domain === 'custom' && !createdMiniVerseId && !editMiniVerse) {
      setIsLoading(true);
      try {
        const data = {
          name, description, domain, system_prompt: systemPrompt, icon, color,
          enable_web_search: enableWebSearch, enable_agentic: enableAgentic
        };
        const id = await createMiniVerse(data);
        if (id) {
          setCreatedMiniVerseId(id);
          await selectMiniVerse(id);
          setCurrentStep(steps[currentStepIndex + 1]);
        } else {
          error('Failed to create Mini Verse');
        }
      } finally {
        setIsLoading(false);
      }
      return;
    }
    if (canGoNext) setCurrentStep(steps[currentStepIndex + 1]);
  };

  const goPrev = () => {
    if (currentStep === 'preset') return; // Can't go back from preset
    // For upload/add_url steps, going back means back to preset selection
    if (currentStep === 'upload' || currentStep === 'add_url') {
      setDomain('');
      setCurrentStep('preset');
      return;
    }
    if (canGoPrev) setCurrentStep(steps[currentStepIndex - 1]);
  };

  if (!isOpen) return null;

  // Get documents/URLs from either editMiniVerse (editing) or currentMiniVerse (quick create)
  const activeMiniVerseData = editMiniVerse || (createdMiniVerseId && currentMiniVerse?.id === createdMiniVerseId ? currentMiniVerse : null);
  const documents = activeMiniVerseData?.documents || [];
  const urls = activeMiniVerseData?.urls || [];

  // Get step label
  const getStepLabel = (step: WizardStep): string => {
    switch (step) {
      case 'preset': return 'Type';
      case 'upload': return 'Upload';
      case 'add_url': return 'Add URL';
      case 'details': return 'Details';
      case 'knowledge': return 'Knowledge';
      case 'test': return 'Test';
      default: return step;
    }
  };

  // Render step indicator
  const renderStepIndicator = () => (
    <div className="wizard-steps">
      {steps.map((step, idx) => (
        <div
          key={step}
          className={`wizard-step ${currentStep === step ? 'active' : ''} ${idx < currentStepIndex ? 'completed' : ''}`}
          onClick={() => {
            if (idx === 0) {
              setDomain('');
              setCurrentStep('preset');
            } else if (idx <= currentStepIndex) {
              setCurrentStep(step);
            }
          }}
        >
          <div className="step-number">
            {idx < currentStepIndex ? <Check size={14} /> : idx + 1}
          </div>
          <span className="step-label">{getStepLabel(step)}</span>
        </div>
      ))}
    </div>
  );

  // Render preset selection step
  const renderPresetStep = () => (
    <div className="wizard-content">
      <h3>What type of Mini Verse do you want to create?</h3>
      <div className="preset-grid large">
        {MINIVERSE_DOMAIN_PRESETS.map(preset => (
          <button
            key={preset.domain}
            type="button"
            className={`preset-card`}
            onClick={() => handlePresetChange(preset.domain)}
            style={{ '--preset-color': preset.color } as React.CSSProperties}
          >
            <span className="preset-icon">{preset.icon}</span>
            <span className="preset-name">{preset.name}</span>
            <span className="preset-description">{preset.description}</span>
          </button>
        ))}
      </div>
    </div>
  );

  // Render quick document upload step - supports multiple documents
  const renderUploadStep = () => (
    <div className="wizard-content">
      <h3>📄 Upload Documents</h3>
      <p className="step-description">
        {documents.length === 0
          ? "Upload PDF or document files to create your Mini Verse."
          : "Add more documents or continue to the next step."
        }
      </p>

      {/* Show uploaded documents */}
      {documents.length > 0 && (
        <div className="uploaded-items-list">
          {documents.map(doc => (
            <div key={doc.doc_id} className="uploaded-item">
              <FileText size={16} />
              <span className="uploaded-name">{doc.filename}</span>
              <span className="uploaded-stats">{doc.chunk_count} chunks</span>
              <button
                type="button"
                className="remove-item-btn"
                onClick={() => handleDeleteDocument(doc.doc_id)}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="quick-upload-area">
        <input
          type="file"
          ref={fileInputRef}
          onChange={handleQuickDocumentUpload}
          style={{ display: 'none' }}
          accept=".pdf,.txt,.md,.doc,.docx"
          multiple
        />
        <button
          type="button"
          className="quick-upload-button"
          onClick={() => fileInputRef.current?.click()}
          disabled={isUploading}
        >
          {isUploading ? (
            <>
              <Loader2 size={24} className="spinning" />
              <span>Uploading...</span>
            </>
          ) : (
            <>
              <Upload size={24} />
              <span>{documents.length === 0 ? 'Choose Files' : 'Add More Files'}</span>
              <span className="file-types">PDF, TXT, MD, DOC, DOCX</span>
            </>
          )}
        </button>
      </div>

      {/* Show continue button when at least one document is uploaded */}
      {documents.length > 0 && (
        <div className="step-continue">
          <button type="button" className="continue-button" onClick={goNext}>
            Continue <ChevronRight size={16} />
          </button>
        </div>
      )}
    </div>
  );

  // Render quick URL add step - supports multiple URLs
  const renderAddUrlStep = () => (
    <div className="wizard-content">
      <h3>🔗 Add URLs</h3>
      <p className="step-description">
        {urls.length === 0
          ? "Enter URLs to fetch and index for your Mini Verse."
          : "Add more URLs or continue to the next step."
        }
      </p>

      {/* Show added URLs */}
      {urls.length > 0 && (
        <div className="uploaded-items-list">
          {urls.map(url => (
            <div key={url.id} className="uploaded-item">
              <Link size={16} />
              <span className="uploaded-name">{url.title || url.url}</span>
              <span className={`uploaded-status status-${url.status}`}>
                {url.status === 'indexed' ? '✓' : url.status === 'pending' ? '⏳' : '✗'}
              </span>
              <button
                type="button"
                className="remove-item-btn"
                onClick={() => handleDeleteUrl(url.id)}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="quick-url-area">
        <div className="url-input-row">
          <input
            type="url"
            value={newUrl}
            onChange={e => setNewUrl(e.target.value)}
            placeholder="https://example.com/page"
            disabled={isAddingUrl}
            onKeyDown={e => { if (e.key === 'Enter' && newUrl.trim()) handleQuickAddUrl(); }}
          />
          <button
            type="button"
            className="add-url-btn"
            onClick={handleQuickAddUrl}
            disabled={isAddingUrl || !newUrl.trim()}
          >
            {isAddingUrl ? <Loader2 size={18} className="spinning" /> : <Plus size={18} />}
          </button>
        </div>
      </div>

      {/* Show continue button when at least one URL is added */}
      {urls.length > 0 && (
        <div className="step-continue">
          <button type="button" className="continue-button" onClick={goNext}>
            Continue <ChevronRight size={16} />
          </button>
        </div>
      )}
    </div>
  );

  // Render details step
  const renderDetailsStep = () => (
    <div className="wizard-content">
      <div className="form-row">
        <div className="form-group flex-grow">
          <label>Name</label>
          <input type="text" value={name} onChange={e => setName(e.target.value)} placeholder="My Mini Verse" required />
        </div>
        <div className="form-group small">
          <label>Icon</label>
          <input type="text" value={icon} onChange={e => setIcon(e.target.value)} maxLength={2} />
        </div>
        <div className="form-group small">
          <label>Color</label>
          <input type="color" value={color} onChange={e => setColor(e.target.value)} />
        </div>
      </div>
      <div className="form-group">
        <label>Description</label>
        <input type="text" value={description} onChange={e => setDescription(e.target.value)} placeholder="What is this Mini Verse for?" />
      </div>
      <div className="form-group">
        <label>System Prompt</label>
        <textarea value={systemPrompt} onChange={e => setSystemPrompt(e.target.value)} placeholder="Custom instructions for the AI..." rows={4} />
      </div>
      {showFeatureToggles && (
        <div className="feature-toggles">
          <label className="toggle-item">
            <input type="checkbox" checked={enableWebSearch} onChange={e => setEnableWebSearch(e.target.checked)} />
            <Globe size={16} />
            <span>Enable Web Search</span>
            <span className="toggle-hint">AI can search the web for current information</span>
          </label>
          <label className="toggle-item">
            <input type="checkbox" checked={enableAgentic} onChange={e => setEnableAgentic(e.target.checked)} />
            <span>🤖</span>
            <span>Enable Agentic Mode</span>
            <span className="toggle-hint">AI can use tools to complete tasks</span>
          </label>
        </div>
      )}

      {/* Show indexed knowledge for quick-created miniverses */}
      {domain === 'document_qa' && documents.length > 0 && (
        <div className="indexed-knowledge-preview">
          <div className="indexed-header">
            <FileText size={16} />
            <span>Indexed Document</span>
          </div>
          <div className="indexed-items">
            {documents.map(doc => (
              <div key={doc.doc_id} className="indexed-item">
                <span className="indexed-name">{doc.filename}</span>
                <span className="indexed-stats">{doc.chunk_count} chunks</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {domain === 'url_qa' && urls.length > 0 && (
        <div className="indexed-knowledge-preview">
          <div className="indexed-header">
            <Link size={16} />
            <span>Indexed URL</span>
          </div>
          <div className="indexed-items">
            {urls.map(urlItem => (
              <div key={urlItem.id} className="indexed-item">
                <span className="indexed-name">{urlItem.title || urlItem.url}</span>
                <span className="indexed-stats">{urlItem.chunk_count} chunks</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  // Render knowledge step (documents + URLs for Custom domain when editing)
  const renderKnowledgeStep = () => (
    <div className="wizard-content">
      <h3>Add Knowledge Sources</h3>

      {/* Documents Section */}
      {showDocuments && (
        <div className="knowledge-section">
          <div className="section-header">
            <label><FileText size={16} /> Documents ({documents.length})</label>
            <input type="file" ref={fileInputRef} onChange={handleFileUpload} style={{ display: 'none' }} accept=".pdf,.txt,.md,.doc,.docx" />
            <button type="button" className="upload-button" onClick={() => fileInputRef.current?.click()} disabled={isUploading}>
              {isUploading ? <Loader2 size={14} className="spinning" /> : <Upload size={14} />} Upload
            </button>
          </div>
          <div className="documents-list">
            {documents.map(doc => (
              <div key={doc.doc_id} className="document-item">
                <FileText size={16} />
                <div className="document-info">
                  <span className="document-name">{doc.filename}</span>
                  <span className="document-meta">{doc.chunk_count} chunks</span>
                </div>
                <button type="button" className="delete-doc-button" onClick={() => handleDeleteDocument(doc.doc_id)}><Trash2 size={14} /></button>
              </div>
            ))}
            {documents.length === 0 && <div className="no-documents">No documents uploaded yet</div>}
          </div>
        </div>
      )}

      {/* URLs Section */}
      {showUrls && (
        <div className="knowledge-section">
          <div className="section-header">
            <label><Link size={16} /> URLs ({urls.length})</label>
          </div>
          <div className="url-input-row">
            <input type="url" value={newUrl} onChange={e => setNewUrl(e.target.value)} placeholder="https://example.com/page" />
            <button type="button" className="add-url-button" onClick={handleAddUrl} disabled={isAddingUrl || !newUrl.trim()}>
              {isAddingUrl ? <Loader2 size={14} className="spinning" /> : <Link size={14} />} Add
            </button>
          </div>
          <div className="urls-list">
            {urls.map((url: MiniVerseURL) => (
              <div key={url.id} className={`url-item ${url.status}`}>
                <Globe size={16} />
                <div className="url-info">
                  <span className="url-title">{url.title || url.url}</span>
                  <span className="url-meta">{url.chunk_count} chunks • {url.status}</span>
                </div>
                <button type="button" className="refresh-url-button" onClick={() => handleRefreshUrl(url.id)} title="Refresh content"><RefreshCw size={14} /></button>
                <button type="button" className="delete-url-button" onClick={() => handleDeleteUrl(url.id)}><Trash2 size={14} /></button>
              </div>
            ))}
            {urls.length === 0 && <div className="no-urls">No URLs added yet</div>}
          </div>
        </div>
      )}
    </div>
  );

  // Render test step
  const renderTestStep = () => (
    <div className="wizard-content">
      <h3>Test Your Mini Verse</h3>
      <p className="test-description">Try a sample question to see how your Mini Verse responds.</p>
      <div className="test-input-row">
        <input type="text" value={testQuery} onChange={e => setTestQuery(e.target.value)} placeholder="Ask a test question..." />
        <button type="button" className="test-button" onClick={handleTest} disabled={isTesting || !testQuery.trim()}>
          {isTesting ? <Loader2 size={14} className="spinning" /> : <Play size={14} />} Test
        </button>
      </div>
      {testResponse && (
        <div className="test-response">
          <label>Response:</label>
          <div className="response-content">{testResponse}</div>
        </div>
      )}
    </div>
  );

  // Determine if we should show actions
  const isUploadStep = ['upload', 'add_url'].includes(currentStep);
  const isLastStep = currentStepIndex === steps.length - 1;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="miniverse-settings-modal wizard-mode" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <h2>{editMiniVerse ? 'Edit Mini Verse' : 'Create Mini Verse'}</h2>
          <button className="close-button" onClick={onClose}><X size={20} /></button>
        </div>

        {renderStepIndicator()}

        <form onSubmit={handleSubmit} className="miniverse-settings-form">
          {currentStep === 'preset' && renderPresetStep()}
          {currentStep === 'upload' && renderUploadStep()}
          {currentStep === 'add_url' && renderAddUrlStep()}
          {currentStep === 'details' && renderDetailsStep()}
          {currentStep === 'knowledge' && renderKnowledgeStep()}
          {currentStep === 'test' && renderTestStep()}

          {/* Show actions except on preset selection and upload/url steps */}
          {currentStep !== 'preset' && !isUploadStep && (
            <div className="wizard-actions">
              <button type="button" className="prev-button" onClick={goPrev}>
                <ChevronLeft size={16} /> Back
              </button>
              <div className="action-spacer" />
              {canGoNext && !isLastStep ? (
                <button type="button" className="next-button" onClick={goNext}>
                  Next <ChevronRight size={16} />
                </button>
              ) : (
                <button type="submit" className="submit-button" disabled={isLoading}>
                  {isLoading ? <Loader2 size={16} className="spinning" /> : null}
                  {editMiniVerse ? 'Save Changes' : 'Finish'}
                </button>
              )}
            </div>
          )}
        </form>
      </div>
    </div>
  );
};

