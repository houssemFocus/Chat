import React, { useState, useEffect, useRef, useCallback } from 'react';
import { X, Upload, Trash2, FileText, Loader2, Link, Globe, RefreshCw, ChevronRight, ChevronLeft, Play, Check, Plus, ArrowLeft, Sparkles } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { useMiniVerse } from '../contexts/MiniVerseContext';
import { useChat } from '../contexts/ChatContext';
import { useNotification } from '../contexts/NotificationContext';
import { useAuth } from '../contexts/AuthContext';
import { useTranslation } from '../i18n';
import { MiniVerse, MINIVERSE_DOMAIN_PRESETS, MiniVerseURL, MiniVerseDocument } from '../types';
import { ThinkingBlock } from './ThinkingBlock';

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
  const { createMiniVerse, updateMiniVerse, uploadDocument, deleteDocument, addUrl, deleteUrl, refreshUrl, selectMiniVerse, enhancePrompt } = useMiniVerse();
  const { settings } = useChat();
  const { success, error } = useNotification();
  const { token } = useAuth();
  const { t } = useTranslation();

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
  const [testThinking, setTestThinking] = useState('');
  const [isTesting, setIsTesting] = useState(false);
  const [isEnhancing, setIsEnhancing] = useState(false);
  const [testRagInfo, setTestRagInfo] = useState<{ used: boolean; chunks: number } | null>(null);

  // Created miniverse (for quick create flow)
  const [createdMiniVerseId, setCreatedMiniVerseId] = useState<string | null>(null);

  // Local state for uploaded documents and URLs (tracks what's been uploaded in this session)
  const [uploadedDocs, setUploadedDocs] = useState<MiniVerseDocument[]>([]);
  const [uploadedUrls, setUploadedUrls] = useState<MiniVerseURL[]>([]);

  // PENDING STATE: Files and URLs waiting to be uploaded when user clicks "Finish"
  // These are NOT saved to the database until the Mini Verse is created
  const [pendingFiles, setPendingFiles] = useState<File[]>([]);
  const [pendingUrls, setPendingUrls] = useState<string[]>([]);

  // State for existing documents and URLs loaded from backend when editing
  const [existingDocs, setExistingDocs] = useState<MiniVerseDocument[]>([]);
  const [existingUrls, setExistingUrls] = useState<MiniVerseURL[]>([]);
  const [isLoadingData, setIsLoadingData] = useState(false);

  // Drag and drop state
  const [isDragging, setIsDragging] = useState(false);

  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);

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

  const fileInputRef = useRef<HTMLInputElement>(null);
  const dropZoneRef = useRef<HTMLDivElement>(null);

  // Fetch full Mini Verse data (including documents and URLs) when editing
  useEffect(() => {
    const fetchMiniVerseData = async () => {
      if (!editMiniVerse?.id || !isOpen) return;

      setIsLoadingData(true);
      try {
        const response = await fetch(`/api/miniverses/${editMiniVerse.id}`, {
          credentials: 'include',
          headers: {
            'Content-Type': 'application/json',
          },
        });

        if (response.ok) {
          const data = await response.json();
          const miniverse = data.miniverse;

          // Set form fields from the fetched data
          setName(miniverse.name);
          setDescription(miniverse.description || '');
          setDomain(miniverse.domain);
          setSystemPrompt(miniverse.system_prompt || '');
          setIcon(miniverse.icon);
          setColor(miniverse.color);
          setEnableWebSearch(miniverse.enable_web_search || false);
          setEnableAgentic(miniverse.enable_agentic || false);

          // Set existing documents and URLs
          setExistingDocs(miniverse.documents || []);
          setExistingUrls(miniverse.urls || []);
        }
      } catch (err) {
        console.error('Error fetching Mini Verse data:', err);
      } finally {
        setIsLoadingData(false);
      }
    };

    if (editMiniVerse) {
      fetchMiniVerseData();
      setCurrentStep('details'); // Skip preset selection when editing
    } else {
      resetForm();
      setCurrentStep('preset');
    }
  }, [editMiniVerse, isOpen]);

  // Handle Escape key to close modal
  useEffect(() => {
    if (!isOpen) return;

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };

    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [isOpen, onClose]);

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
    setTestRagInfo(null);
    setCreatedMiniVerseId(null);
    setNewUrl('');
    setUploadedDocs([]);
    setUploadedUrls([]);
    setExistingDocs([]);
    setExistingUrls([]);
    setPendingFiles([]);
    setPendingUrls([]);
    setIsDragging(false);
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

  // Get current preset capabilities
  const currentPreset = MINIVERSE_DOMAIN_PRESETS.find(p => p.domain === domain);
  const capabilities = currentPreset?.capabilities || { documents: false, urls: false, webSearch: false, agentic: false };
  const hints = currentPreset?.hints || { contentLabel: 'Content', contentDescription: '' };

  // Determine what features are available for each domain using capabilities
  const showDocuments = capabilities.documents;
  const showUrls = capabilities.urls;
  const showFeatureToggles = capabilities.webSearch || capabilities.agentic;

  // Get the current miniverse for editing or quick-created one
  const activeMiniVerseId = editMiniVerse?.id || createdMiniVerseId;

  const handleSubmit = async () => {
    if (!name.trim()) {
      error(t.nameIsRequired);
      return;
    }

    setIsLoading(true);
    try {
      const data = {
        name, description, domain, system_prompt: systemPrompt, icon, color,
        enable_web_search: enableWebSearch, enable_agentic: enableAgentic
      };

      if (editMiniVerse) {
        // Edit mode: just update the settings
        const updated = await updateMiniVerse(editMiniVerse.id, data);
        if (updated) {
          success(t.miniVerseUpdated);
          onClose();
        } else {
          error(t.failedToUpdateMiniVerse);
        }
      } else {
        // Creation mode: Create Mini Verse, then upload all pending files and URLs
        const id = await createMiniVerse(data);
        if (!id) {
          error(t.failedToCreateMiniVerse);
          return;
        }

        // Upload all pending files with progress tracking
        const totalItems = pendingFiles.length + pendingUrls.length;
        let uploadErrors = 0;
        let processedCount = 0;

        if (totalItems > 0) {
          setUploadProgress({
            isProcessing: true,
            currentFile: '',
            processedCount: 0,
            totalCount: totalItems,
            status: 'uploading'
          });
        }

        for (const file of pendingFiles) {
          setUploadProgress(prev => ({
            ...prev,
            currentFile: file.name,
            status: 'uploading'
          }));

          const docResult = await uploadDocument(id, file, settings.model);

          if (docResult) {
            processedCount++;
            setUploadProgress(prev => ({
              ...prev,
              processedCount,
              status: 'indexing'
            }));
          } else {
            uploadErrors++;
            console.error(`Failed to upload file: ${file.name}`);
          }
        }

        // Add all pending URLs with progress tracking
        for (const url of pendingUrls) {
          setUploadProgress(prev => ({
            ...prev,
            currentFile: url,
            status: 'uploading'
          }));

          const urlResult = await addUrl(id, url);

          if (urlResult) {
            processedCount++;
            setUploadProgress(prev => ({
              ...prev,
              processedCount,
              status: 'indexing'
            }));
          } else {
            uploadErrors++;
            console.error(`Failed to add URL: ${url}`);
          }
        }

        // Mark as complete
        if (totalItems > 0) {
          setUploadProgress(prev => ({
            ...prev,
            status: 'complete'
          }));

          // Reset after a short delay
          setTimeout(() => {
            setUploadProgress({
              isProcessing: false,
              currentFile: '',
              processedCount: 0,
              totalCount: 0,
              status: 'idle'
            });
          }, 1500);
        }

        if (uploadErrors > 0) {
          success(t.miniVerseCreatedWithErrors.replace('{count}', String(uploadErrors)));
        } else {
          success(t.miniVerseCreated);
        }

        await selectMiniVerse(id);
        onClose();
      }
    } finally {
      setIsLoading(false);
    }
  };

  // Process files for upload - stores files in pending state (NOT uploaded until Finish)
  const processFilesForUpload = useCallback(async (files: FileList | File[]) => {
    if (!files || files.length === 0) return;

    const fileArray = Array.from(files);

    // If this is the first file and name is empty, set name from file
    if (pendingFiles.length === 0 && !name) {
      const firstFile = fileArray[0];
      const fileName = firstFile.name.replace(/\.[^/.]+$/, '');
      setName(fileName);
    }

    // Add files to pending state - they will be uploaded when user clicks "Finish"
    setPendingFiles(prev => [...prev, ...fileArray]);
    success(`${fileArray.length} ${t.filesAdded}`);

    if (fileInputRef.current) fileInputRef.current.value = '';
  }, [pendingFiles.length, name, success]);

  // Quick create: Upload documents via file input
  const handleQuickDocumentUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files) await processFilesForUpload(files);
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
    if (e.currentTarget === e.target) {
      setIsDragging(false);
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

    const files = e.dataTransfer.files;
    if (files && files.length > 0) {
      // Filter to only supported file types
      const supportedFiles = Array.from(files).filter(file => {
        const ext = file.name.split('.').pop()?.toLowerCase();
        return ['pdf', 'txt', 'md', 'doc', 'docx'].includes(ext || '');
      });

      if (supportedFiles.length > 0) {
        await processFilesForUpload(supportedFiles);
      } else {
        error(t.uploadSupportedTypes);
      }
    }
  }, [processFilesForUpload, error]);

  const handleQuickAddUrl = async () => {
    let urlToProcess = newUrl.trim();
    if (!urlToProcess) return;

    // Normalize URL: add https:// if scheme is missing
    if (urlToProcess && !/^https?:\/\//i.test(urlToProcess)) {
      urlToProcess = 'https://' + urlToProcess;
    }

    try {
      new URL(urlToProcess);
    } catch {
      error(t.pleaseEnterValidUrl);
      return;
    }

    // Check for duplicate URLs
    if (pendingUrls.includes(urlToProcess)) {
      error(t.urlAlreadyAdded);
      setNewUrl('');
      return;
    }

    // If this is the first URL and name is empty, set name from URL hostname
    if (pendingUrls.length === 0 && !name) {
      const urlObj = new URL(urlToProcess);
      const urlName = urlObj.hostname.replace('www.', '');
      setName(urlName);
    }

    // Add URL to pending state - will be indexed when user clicks "Finish"
    setPendingUrls(prev => [...prev, urlToProcess]);
    success(t.urlAdded);
    setNewUrl('');
  };

  // File upload handler - works for both editing and creation flows
  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // For editing mode, upload directly to the existing Mini Verse
    if (editMiniVerse) {
      setIsUploading(true);
      setUploadProgress({
        isProcessing: true,
        currentFile: file.name,
        processedCount: 0,
        totalCount: 1,
        status: 'uploading'
      });

      try {
        const docResult = await uploadDocument(editMiniVerse.id, file, settings.model);
        if (docResult) {
          setUploadProgress(prev => ({
            ...prev,
            processedCount: 1,
            status: 'complete'
          }));
          success(`${t.documentUploaded}: "${file.name}"`);
          setUploadedDocs(prev => [...prev, docResult]);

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
        } else {
          error(t.failedToUploadDocument);
          setUploadProgress({
            isProcessing: false,
            currentFile: '',
            processedCount: 0,
            totalCount: 0,
            status: 'idle'
          });
        }
      } finally {
        setIsUploading(false);
        if (fileInputRef.current) fileInputRef.current.value = '';
      }
    } else {
      // For creation mode, add to pending state
      setPendingFiles(prev => [...prev, file]);
      success(`${t.fileAdded}: "${file.name}"`);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  // Delete a pending file (creation mode) or uploaded document (edit mode)
  const handleDeleteDocument = async (docId: string) => {
    // For edit mode, delete from server
    if (editMiniVerse) {
      const deleted = await deleteDocument(editMiniVerse.id, docId);
      if (deleted) {
        success(t.documentDeleted);
        setUploadedDocs(prev => prev.filter(d => d.doc_id !== docId));
        setExistingDocs(prev => prev.filter(d => d.doc_id !== docId));
      } else {
        error(t.failedToDeleteDocument);
      }
    }
  };

  // Remove a pending file by index (for creation mode)
  const handleRemovePendingFile = (index: number) => {
    setPendingFiles(prev => prev.filter((_, i) => i !== index));
    success(t.fileRemoved);
  };

  // Remove a pending URL by index (for creation mode)
  const handleRemovePendingUrl = (index: number) => {
    setPendingUrls(prev => prev.filter((_, i) => i !== index));
    success(t.urlRemoved);
  };

  const handleAddUrl = async () => {
    let urlToProcess = newUrl.trim();
    if (!urlToProcess) return;

    // Normalize URL: add https:// if scheme is missing
    if (urlToProcess && !/^https?:\/\//i.test(urlToProcess)) {
      urlToProcess = 'https://' + urlToProcess;
    }

    try {
      new URL(urlToProcess);
    } catch {
      error(t.pleaseEnterValidUrl);
      return;
    }

    // For editing mode, add URL directly to the existing Mini Verse
    if (editMiniVerse) {
      setIsAddingUrl(true);
      try {
        const result = await addUrl(editMiniVerse.id, urlToProcess);
        if (result) {
          success(t.urlAddedIndexed);
          setNewUrl('');
          setUploadedUrls(prev => [...prev, result]);
        } else {
          error(t.failedToAddUrl);
        }
      } finally {
        setIsAddingUrl(false);
      }
    } else {
      // For creation mode, add to pending state
      if (pendingUrls.includes(urlToProcess)) {
        error(t.urlAlreadyAdded);
        setNewUrl('');
        return;
      }
      setPendingUrls(prev => [...prev, urlToProcess]);
      success(t.urlAdded);
      setNewUrl('');
    }
  };

  const handleDeleteUrl = async (urlId: number) => {
    // Only for edit mode - delete from server
    if (!editMiniVerse) return;

    const deleted = await deleteUrl(editMiniVerse.id, urlId);
    if (deleted) {
      success(t.urlRemoved);
      setUploadedUrls(prev => prev.filter(u => u.id !== urlId));
      setExistingUrls(prev => prev.filter(u => u.id !== urlId));
    } else {
      error(t.failedToRemoveUrl);
    }
  };

  const handleRefreshUrl = async (urlId: number) => {
    if (!activeMiniVerseId) return;
    const refreshed = await refreshUrl(activeMiniVerseId, urlId);
    if (refreshed) {
      success(t.urlContentRefreshed);
    } else {
      error(t.failedToRefreshUrl);
    }
  };

  // Test configuration - uses streaming endpoint with thinking support
  const handleTest = async () => {
    if (!testQuery.trim()) {
      error(t.pleaseEnterTestQuestion);
      return;
    }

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
          miniverse_id: editMiniVerse?.id,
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

              // Handle errors
              if (data.error) {
                error(data.error);
              }
            } catch { }
          }
        }
      }
    } catch (err) {
      console.error('Test error:', err);
      error(t.testFailed);
    } finally {
      setIsTesting(false);
    }
  };

  // Enhance the test query prompt using AI
  const handleEnhancePrompt = async () => {
    if (!testQuery.trim() || isEnhancing) return;

    // Need a miniverse_id for the enhance endpoint
    const miniVerseId = editMiniVerse?.id || createdMiniVerseId;
    if (!miniVerseId) {
      // For new Mini Verses without an ID yet, use the generic enhance endpoint
      setIsEnhancing(true);
      try {
        const response = await fetch('/api/prompt/enhance', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            // Authorization header removed
          },
          credentials: 'include',
          body: JSON.stringify({ prompt: testQuery }),
        });
        if (response.ok) {
          const data = await response.json();
          if (data.enhancedPrompt) {
            setTestQuery(data.enhancedPrompt);
          }
        }
      } catch (err) {
        console.error('Error enhancing prompt:', err);
      } finally {
        setIsEnhancing(false);
      }
      return;
    }

    setIsEnhancing(true);
    try {
      const enhanced = await enhancePrompt(miniVerseId, testQuery, settings.model);
      if (enhanced) {
        setTestQuery(enhanced);
      }
    } catch (err) {
      console.error('Error enhancing prompt:', err);
    } finally {
      setIsEnhancing(false);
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
      error(t.pleaseSelectPreset);
      return;
    }
    if (currentStep === 'details' && !name.trim()) {
      error(t.nameIsRequired);
      return;
    }
    // Just navigate to the next step - Mini Verse will be created on Finish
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

  // Get documents/URLs: Combine existing data (loaded from backend) with newly uploaded items
  // For editing: existingDocs/existingUrls come from the API fetch, uploadedDocs/uploadedUrls are new additions
  // For new creation: only uploadedDocs/uploadedUrls are used
  const documents = editMiniVerse
    ? [...existingDocs, ...uploadedDocs]
    : uploadedDocs;
  const urls = editMiniVerse
    ? [...existingUrls, ...uploadedUrls]
    : uploadedUrls;

  // Get step label
  const getStepLabel = (step: WizardStep): string => {
    switch (step) {
      case 'preset': return t.typeStep;
      case 'upload': return t.uploadStep;
      case 'add_url': return t.addUrlStep;
      case 'details': return t.detailsStep;
      case 'knowledge': return t.knowledgeStep;
      case 'test': return t.testStep;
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

  // Get translated hints for content labels and descriptions
  const getTranslatedHints = (domainType: string): { contentLabel: string; contentDescription: string } => {
    switch (domainType) {
      case 'document_qa':
        return { contentLabel: t.documentQAContentLabel, contentDescription: t.documentQAContentDescription };
      case 'url_qa':
        return { contentLabel: t.urlQAContentLabel, contentDescription: t.urlQAContentDescription };
      case 'custom':
        return { contentLabel: t.customContentLabel, contentDescription: t.customContentDescription };
      default:
        return { contentLabel: t.contentStep, contentDescription: '' };
    }
  };

  // Get translated hints based on current domain
  const translatedHints = getTranslatedHints(domain);

  // Render preset selection step
  const renderPresetStep = () => (
    <div className="wizard-content">
      <h3>{t.whatTypeMiniVerse}</h3>
      <div className="preset-grid large">
        {MINIVERSE_DOMAIN_PRESETS.map(preset => {
          const presetText = getPresetTranslation(preset.domain);
          return (
            <button
              key={preset.domain}
              type="button"
              className={`preset-card`}
              onClick={() => handlePresetChange(preset.domain)}
              style={{ '--preset-color': preset.color } as React.CSSProperties}
            >
              <span className="preset-icon">{preset.icon}</span>
              <span className="preset-name">{presetText.name}</span>
              <span className="preset-description">{presetText.description}</span>
              <div className="preset-capabilities">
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
  );

  // Render quick document upload step - supports multiple documents with drag & drop
  const renderUploadStep = () => (
    <div className="wizard-content">
      <h3>📄 {t.uploadDocuments}</h3>
      <p className="step-description">
        {pendingFiles.length === 0
          ? t.dragDropOrClick
          : t.addMoreOrContinue
        }
      </p>

      {/* Show pending files (not yet uploaded - waiting for Finish) */}
      {pendingFiles.length > 0 && (
        <div className="uploaded-items-list">
          {pendingFiles.map((file, index) => (
            <div key={`pending-${index}-${file.name}`} className="uploaded-item">
              <FileText size={16} />
              <span className="uploaded-name">{file.name}</span>
              <span className="uploaded-stats pending">{t.readyToUpload}</span>
              <button
                type="button"
                className="remove-item-btn"
                onClick={() => handleRemovePendingFile(index)}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Drag & Drop Upload Area */}
      <div
        ref={dropZoneRef}
        className={`drag-drop-upload-area ${isDragging ? 'dragging' : ''}`}
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
      >
        <input
          type="file"
          ref={fileInputRef}
          onChange={handleQuickDocumentUpload}
          style={{ display: 'none' }}
          accept=".pdf,.txt,.md,.doc,.docx"
          multiple
        />
        {isDragging ? (
          <div className="upload-drop-prompt">
            <Upload size={48} />
            <span>{t.dropFilesHereMiniVerse}</span>
          </div>
        ) : (
          <div className="upload-prompt">
            <Upload size={40} />
            <span className="upload-main-text">
              {pendingFiles.length === 0 ? t.dragDropFilesHere : t.addMoreFiles}
            </span>
            <span className="upload-sub-text">{t.orClickToBrowse}</span>
            <span className="upload-file-types">{t.supportedFileTypes}</span>
          </div>
        )}
      </div>

      {/* Show continue button when at least one file is added */}
      {pendingFiles.length > 0 && (
        <div className="step-continue">
          <button type="button" className="continue-button" onClick={goNext}>
            {t.continue} <ChevronRight size={16} />
          </button>
        </div>
      )}
    </div>
  );

  // Render quick URL add step - supports multiple URLs
  const renderAddUrlStep = () => (
    <div className="wizard-content">
      <h3>🔗 {t.addUrls}</h3>
      <p className="step-description">
        {pendingUrls.length === 0
          ? t.enterUrlsToIndex
          : t.addMoreUrlsOrContinue
        }
      </p>

      {/* Show pending URLs (not yet indexed - waiting for Finish) */}
      {pendingUrls.length > 0 && (
        <div className="uploaded-items-list">
          {pendingUrls.map((url, index) => (
            <div key={`pending-url-${index}`} className="uploaded-item">
              <Link size={16} />
              <span className="uploaded-name">{url}</span>
              <span className="uploaded-stats pending">{t.readyToIndex}</span>
              <button
                type="button"
                className="remove-item-btn"
                onClick={() => handleRemovePendingUrl(index)}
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
            onKeyDown={e => {
              if (e.key === 'Enter') {
                e.preventDefault();
                if (newUrl.trim()) handleQuickAddUrl();
              }
            }}
          />
          <button
            type="button"
            className="add-url-btn"
            onClick={handleQuickAddUrl}
            disabled={!newUrl.trim()}
          >
            <Plus size={18} />
          </button>
        </div>
      </div>

      {/* Show continue button when at least one URL is added */}
      {pendingUrls.length > 0 && (
        <div className="step-continue">
          <button type="button" className="continue-button" onClick={goNext}>
            {t.continue} <ChevronRight size={16} />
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
          <label>{t.name}</label>
          <input type="text" value={name} onChange={e => setName(e.target.value)} placeholder={t.myMiniVerse} required />
        </div>
        <div className="form-group small">
          <label>{t.icon}</label>
          <input type="text" value={icon} onChange={e => setIcon(e.target.value)} maxLength={2} />
        </div>
        <div className="form-group small">
          <label>{t.color}</label>
          <input type="color" value={color} onChange={e => setColor(e.target.value)} />
        </div>
      </div>
      <div className="form-group">
        <label>{t.description}</label>
        <input type="text" value={description} onChange={e => setDescription(e.target.value)} placeholder={t.whatIsMiniVerseFor} />
      </div>
      <div className="form-group">
        <label>{t.systemPrompt}</label>
        <textarea value={systemPrompt} onChange={e => setSystemPrompt(e.target.value)} placeholder={t.customInstructions} rows={4} />
      </div>
      {/* Feature Toggles Section */}
      <div className="feature-toggles-section">
        <label className="section-label">{t.features}</label>

        {/* Show available toggles based on capabilities */}
        {showFeatureToggles ? (
          <div className="feature-toggles">
            {capabilities.webSearch && (
              <label className="toggle-item">
                <input type="checkbox" checked={enableWebSearch} onChange={e => setEnableWebSearch(e.target.checked)} />
                <Globe size={16} />
                <span>{t.enableWebSearch}</span>
                <span className="toggle-hint">{t.webSearchHint}</span>
              </label>
            )}
            {capabilities.agentic && (
              <label className="toggle-item">
                <input type="checkbox" checked={enableAgentic} onChange={e => setEnableAgentic(e.target.checked)} />
                <span>🤖</span>
                <span>{t.enableAgenticMode}</span>
                <span className="toggle-hint">{t.agenticHint}</span>
              </label>
            )}
          </div>
        ) : (
          /* Show explanation why features are not available */
          <div className="feature-unavailable-notice">
            <span className="notice-icon">ℹ️</span>
            <span className="notice-text">
              {hints.featureExplanation || t.featuresOnlyInCustomMode}
            </span>
          </div>
        )}
      </div>

      {/* Show pending files for creation mode */}
      {!editMiniVerse && domain === 'document_qa' && pendingFiles.length > 0 && (
        <div className="indexed-knowledge-preview">
          <div className="indexed-header">
            <FileText size={16} />
            <span>{t.documentsToUpload}</span>
          </div>
          <div className="indexed-items">
            {pendingFiles.map((file, idx) => (
              <div key={`pending-doc-${idx}`} className="indexed-item">
                <span className="indexed-name">{file.name}</span>
                <span className="indexed-stats pending">{t.readyToUpload}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Show pending URLs for creation mode */}
      {!editMiniVerse && domain === 'url_qa' && pendingUrls.length > 0 && (
        <div className="indexed-knowledge-preview">
          <div className="indexed-header">
            <Link size={16} />
            <span>{t.urlsToIndex}</span>
          </div>
          <div className="indexed-items">
            {pendingUrls.map((url, idx) => (
              <div key={`pending-url-${idx}`} className="indexed-item">
                <span className="indexed-name">{url}</span>
                <span className="indexed-stats pending">{t.readyToIndex}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  // Render knowledge step (documents + URLs based on domain capabilities)
  // This is used in edit mode and for Custom domain creation
  const renderKnowledgeStep = () => {
    // For edit mode, use actual documents/URLs from server
    // For creation mode, use pending files/URLs
    const docsToShow = editMiniVerse ? documents : [];
    const urlsToShow = editMiniVerse ? urls : [];
    const pendingDocsCount = editMiniVerse ? 0 : pendingFiles.length;
    const pendingUrlsCount = editMiniVerse ? 0 : pendingUrls.length;

    return (
      <div className="wizard-content">
        <h3>{translatedHints.contentLabel}</h3>
        <p className="step-description">{translatedHints.contentDescription}</p>

        {/* Documents Section - only shown if domain supports documents */}
        {showDocuments && (
          <div className="knowledge-section">
            <div className="section-header">
              <label><FileText size={16} /> {t.documentsSection} ({docsToShow.length + pendingDocsCount})</label>
              <input type="file" ref={fileInputRef} onChange={handleFileUpload} style={{ display: 'none' }} accept=".pdf,.txt,.md,.doc,.docx" />
              <button type="button" className="upload-button" onClick={() => fileInputRef.current?.click()} disabled={isUploading}>
                {isUploading ? <Loader2 size={14} className="spinning" /> : <Upload size={14} />} {t.upload}
              </button>
            </div>
            <div className="documents-list">
              {/* Show existing documents (edit mode) */}
              {docsToShow.map(doc => (
                <div key={doc.doc_id} className="document-item">
                  <FileText size={16} />
                  <div className="document-info">
                    <span className="document-name">{doc.filename}</span>
                    <span className="document-meta">{doc.chunk_count} {t.chunksIndicator}</span>
                  </div>
                  <button type="button" className="delete-doc-button" onClick={() => handleDeleteDocument(doc.doc_id)}><Trash2 size={14} /></button>
                </div>
              ))}
              {/* Show pending files (creation mode) */}
              {!editMiniVerse && pendingFiles.map((file, idx) => (
                <div key={`pending-${idx}`} className="document-item pending">
                  <FileText size={16} />
                  <div className="document-info">
                    <span className="document-name">{file.name}</span>
                    <span className="document-meta pending">{t.readyToUpload}</span>
                  </div>
                  <button type="button" className="delete-doc-button" onClick={() => handleRemovePendingFile(idx)}><Trash2 size={14} /></button>
                </div>
              ))}
              {docsToShow.length === 0 && pendingDocsCount === 0 && <div className="no-documents">{t.noDocsAddedYet}</div>}
            </div>
          </div>
        )}

        {/* URLs Section - only shown if domain supports URLs */}
        {showUrls && (
          <div className="knowledge-section">
            <div className="section-header">
              <label><Link size={16} /> {t.urlsSection} ({urlsToShow.length + pendingUrlsCount})</label>
            </div>
            <div className="url-input-row">
              <input
                type="url"
                value={newUrl}
                onChange={e => setNewUrl(e.target.value)}
                placeholder="https://example.com/page"
                onKeyDown={e => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    if (newUrl.trim()) handleAddUrl();
                  }
                }}
              />
              <button type="button" className="add-url-button" onClick={handleAddUrl} disabled={isAddingUrl || !newUrl.trim()}>
                {isAddingUrl ? <Loader2 size={14} className="spinning" /> : <Link size={14} />} {t.add}
              </button>
            </div>
            <div className="urls-list">
              {/* Show existing URLs (edit mode) */}
              {urlsToShow.map((url: MiniVerseURL) => (
                <div key={url.id} className={`url-item ${url.status}`}>
                  <Globe size={16} />
                  <div className="url-info">
                    <span className="url-title">{url.title || url.url}</span>
                    <span className="url-meta">{url.chunk_count} {t.chunksIndicator} • {url.status}</span>
                  </div>
                  <button type="button" className="refresh-url-button" onClick={() => handleRefreshUrl(url.id)} title={t.refreshContentTooltip}><RefreshCw size={14} /></button>
                  <button type="button" className="delete-url-button" onClick={() => handleDeleteUrl(url.id)}><Trash2 size={14} /></button>
                </div>
              ))}
              {/* Show pending URLs (creation mode) */}
              {!editMiniVerse && pendingUrls.map((url, idx) => (
                <div key={`pending-url-${idx}`} className="url-item pending">
                  <Globe size={16} />
                  <div className="url-info">
                    <span className="url-title">{url}</span>
                    <span className="url-meta pending">{t.readyToIndex}</span>
                  </div>
                  <button type="button" className="delete-url-button" onClick={() => handleRemovePendingUrl(idx)}><Trash2 size={14} /></button>
                </div>
              ))}
              {urlsToShow.length === 0 && pendingUrlsCount === 0 && <div className="no-urls">{t.noUrlsAddedYet}</div>}
            </div>
          </div>
        )}

        {/* Show capability info if not all features are available */}
        {(!showDocuments || !showUrls) && (
          <div className="capability-info">
            <span className="info-icon">💡</span>
            <span className="info-text">
              {!showDocuments && `${t.docUploadNotAvailable} `}
              {!showUrls && `${t.urlIndexingNotAvailable} `}
              {t.chooseCustomForAllFeatures}
            </span>
          </div>
        )}
      </div>
    );
  };

  // Render test step - side-by-side prompt editor and test interface
  const renderTestStep = () => (
    <div className="wizard-content test-step-layout">
      <h3>{t.testRefinePrompt}</h3>
      <p className="test-description">
        {t.testDescription}
        {editMiniVerse
          ? ` ${t.testsUseDocContextShort}`
          : ` ${t.docsIndexedAfterFinishShort}`}
      </p>

      <div className="test-side-by-side">
        {/* Left: System Prompt Editor */}
        <div className="prompt-editor-panel">
          <label className="panel-label">{t.systemPrompt}</label>
          <textarea
            value={systemPrompt}
            onChange={e => setSystemPrompt(e.target.value)}
            placeholder={t.customInstructions}
            className="prompt-textarea"
          />
          <p className="prompt-hint">
            {t.adjustPromptHintShort}
          </p>
        </div>

        {/* Right: Test Interface */}
        <div className="test-interface-panel">
          <label className="panel-label">{t.testYourConfig}</label>
          <div className="test-input-row">
            <input
              type="text"
              value={testQuery}
              onChange={e => setTestQuery(e.target.value)}
              placeholder={t.testPlaceholderShort}
              onKeyDown={e => {
                if (e.key === 'Enter') {
                  e.preventDefault();  // Prevent form submission
                  if (testQuery.trim() && !isTesting) handleTest();
                }
              }}
            />
            <button
              type="button"
              className="enhance-button"
              onClick={handleEnhancePrompt}
              disabled={isEnhancing || !testQuery.trim()}
              title={t.enhancePromptTooltip}
            >
              {isEnhancing ? <Loader2 size={14} className="spinning" /> : <Sparkles size={14} />}
            </button>
            <button type="button" className="test-button" onClick={handleTest} disabled={isTesting || !testQuery.trim()}>
              {isTesting ? <Loader2 size={14} className="spinning" /> : <Play size={14} />} {t.testStep}
            </button>
          </div>

          {(testResponse || testThinking) && (
            <div className="test-response">
              <div className="response-header">
                <label>{t.response}:</label>
                {testRagInfo && (
                  <span className={`rag-indicator ${testRagInfo.used ? 'active' : 'inactive'}`}>
                    {testRagInfo.used
                      ? `📚 ${testRagInfo.chunks} ${t.chunksIndicator}`
                      : `⚠️ ${t.noContextIndicator}`}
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

          {!testResponse && !testThinking && (
            <div className="test-placeholder">
              <span>💡</span>
              <p>{t.testHint}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );

  // Determine if we should show actions
  const isUploadStep = ['upload', 'add_url'].includes(currentStep);
  const isLastStep = currentStepIndex === steps.length - 1;

  return (
    <div className="miniverse-wizard-fullpage">
      {/* Header */}
      <div className="wizard-fullpage-header">
        <button className="wizard-back-button" onClick={onClose}>
          <ArrowLeft size={20} />
          <span>{t.back}</span>
        </button>
        <div className="wizard-header-title">
          {currentPreset && <span className="wizard-header-icon">{currentPreset.icon}</span>}
          <h1>{editMiniVerse ? t.editMiniVerse : t.createMiniVerseTitle}</h1>
        </div>
        <button className="wizard-close-button" onClick={onClose}>
          <X size={20} />
        </button>
      </div>

      {/* Step Indicator */}
      {renderStepIndicator()}

      {/* Main Content Area */}
      <div className="wizard-fullpage-content">
        <div className="wizard-content-inner">
          {isLoadingData ? (
            <div className="wizard-loading">
              <Loader2 size={40} className="spinning" />
              <span>{t.loadingMiniVerseData}</span>
            </div>
          ) : (
            <>
              {currentStep === 'preset' && renderPresetStep()}
              {currentStep === 'upload' && renderUploadStep()}
              {currentStep === 'add_url' && renderAddUrlStep()}
              {currentStep === 'details' && renderDetailsStep()}
              {currentStep === 'knowledge' && renderKnowledgeStep()}
              {currentStep === 'test' && renderTestStep()}
            </>
          )}
        </div>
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

      {/* Footer Navigation */}
      {currentStep !== 'preset' && !isUploadStep && (
        <div className="wizard-fullpage-footer">
          <button type="button" className="wizard-nav-btn prev" onClick={goPrev}>
            <ChevronLeft size={18} /> {t.back}
          </button>
          <div className="wizard-footer-spacer" />
          {canGoNext && !isLastStep ? (
            <button type="button" className="wizard-nav-btn next" onClick={goNext}>
              {t.next} <ChevronRight size={18} />
            </button>
          ) : (
            <button type="button" className="wizard-nav-btn finish" onClick={handleSubmit} disabled={isLoading || uploadProgress.isProcessing}>
              {isLoading ? <Loader2 size={18} className="spinning" /> : <Check size={18} />}
              {editMiniVerse ? t.saveChanges : t.finish}
            </button>
          )}
        </div>
      )}
    </div>
  );
};

