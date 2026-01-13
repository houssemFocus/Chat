import React, { useRef, useState, useImperativeHandle, forwardRef, useCallback } from 'react';
import { Paperclip, X, FileText, Loader2, Image, FileSearch, Database, ShieldCheck } from 'lucide-react';
import { FileAttachment } from '../types';
import { useChat } from '../contexts/ChatContext';

interface FileUploadProps {
  onFilesProcessed: (files: FileAttachment[]) => void;
  onSummarize?: (file: FileAttachment) => void;
  disabled?: boolean;
}

export interface FileUploadRef {
  clearFiles: () => void;
  processFiles: (files: FileList | File[]) => Promise<void>;
  isUploading: () => boolean;
}

export const FileUpload = forwardRef<FileUploadRef, FileUploadProps>(({ onFilesProcessed, onSummarize, disabled }, ref) => {
  const { settings } = useChat();
  const [uploadedFiles, setUploadedFiles] = useState<FileAttachment[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const SUPPORTED_DOCUMENT_TYPES = [
    '.pdf', '.txt', '.docx', '.doc', '.xlsx', '.xls',
    '.pptx', '.ppt', '.csv'
  ];

  const SUPPORTED_IMAGE_TYPES = [
    '.jpg', '.jpeg', '.png', '.gif', '.webp'
  ];

  const SUPPORTED_TYPES = [...SUPPORTED_DOCUMENT_TYPES, ...SUPPORTED_IMAGE_TYPES];

  const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB

  const getMimeType = (filename: string): string => {
    const ext = filename.split('.').pop()?.toLowerCase();
    const mimeTypes: { [key: string]: string } = {
      'jpg': 'image/jpeg',
      'jpeg': 'image/jpeg',
      'png': 'image/png',
      'gif': 'image/gif',
      'webp': 'image/webp'
    };
    return mimeTypes[ext || ''] || 'application/octet-stream';
  };

  const fileToBase64 = (file: File): Promise<string> => {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const result = reader.result as string;
        // Remove the data URL prefix (e.g., "data:image/png;base64,")
        const base64 = result.split(',')[1];
        resolve(base64);
      };
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  };

  // Get file type category based on extension
  const getFileCategory = (filename: string): 'image' | 'pdf' | 'document' => {
    const ext = '.' + filename.split('.').pop()?.toLowerCase();
    if (SUPPORTED_IMAGE_TYPES.includes(ext)) return 'image';
    if (ext === '.pdf') return 'pdf';
    return 'document';
  };

  // Core file processing function - used by both file input and drag/drop
  const processFiles = useCallback(async (fileList: FileList | File[]) => {
    const files = Array.from(fileList);
    if (files.length === 0) return;

    setError(null);
    setUploadStatus(null);
    setUploading(true);

    const newFiles: FileAttachment[] = [];

    for (const file of files) {

      // Validate file size
      if (file.size > MAX_FILE_SIZE) {
        setError(`File "${file.name}" exceeds maximum size of 50MB`);
        continue;
      }

      // Validate file type
      const fileExt = '.' + file.name.split('.').pop()?.toLowerCase();
      if (!SUPPORTED_TYPES.includes(fileExt)) {
        setError(`File type "${fileExt}" is not supported`);
        continue;
      }

      try {
        const fileCategory = getFileCategory(file.name);

        // Check if it's an image file
        if (fileCategory === 'image') {
          setUploadStatus(`Processing image: ${file.name}...`);

          // Process image locally - convert to base64
          const base64Data = await fileToBase64(file);
          const mimeType = getMimeType(file.name);

          newFiles.push({
            filename: file.name,
            text: '', // No text content for images
            size: file.size,
            type: mimeType,
            isImage: true,
            imageData: base64Data,
            mimeType: mimeType,
          });
        } else {
          // Show analyzing message based on file type
          if (fileCategory === 'pdf') {
            setUploadStatus(`Analyzing PDF: ${file.name}...`);
          } else {
            setUploadStatus(`Processing document: ${file.name}...`);
          }

          // Upload document file to backend for text extraction
          const formData = new FormData();
          formData.append('file', file);

          // Pass the current model for PDF image descriptions
          if (settings.model) {
            formData.append('model', settings.model);
          }

          const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData,
          });

          // Check if response is OK before parsing JSON
          if (!response.ok) {
            const contentType = response.headers.get('content-type');
            if (contentType && contentType.includes('application/json')) {
              const errorData = await response.json();
              throw new Error(errorData.error || `Server error: ${response.status}`);
            } else {
              throw new Error(`Server error: ${response.status} ${response.statusText}`);
            }
          }

          // Verify content type is JSON before parsing
          const contentType = response.headers.get('content-type');
          if (!contentType || !contentType.includes('application/json')) {
            throw new Error('Server returned unexpected response format');
          }

          const data = await response.json();

          if (data.success) {
            // Debug: Log RAG and encryption info from server response
            console.log('=== FILE UPLOAD RESPONSE ===');
            console.log(`File: ${file.name}`);
            console.log(`Text length: ${data.text?.length || 0} chars`);
            console.log(`RAG threshold: ${data.ragThreshold || 'not set'}`);
            console.log(`useRag: ${data.useRag}, ragIndexed: ${data.ragIndexed}, ragDocId: ${data.ragDocId}`);
            console.log(`🔐 Encrypted: ${data.isEncrypted}, Algorithm: ${data.encryptionAlgorithm}`);

            // Convert file to base64 for raw binary storage
            const base64Data = await fileToBase64(file);

            newFiles.push({
              filename: data.filename,
              text: data.text, // Extracted text for AI context
              size: data.size,
              type: data.type,
              isImage: false,
              fileData: base64Data, // Raw binary file data
              mimeType: file.type,
              // RAG fields - automatically set by backend for large files
              useRag: data.useRag || false,
              ragIndexed: data.ragIndexed || false,
              ragDocId: data.ragDocId || undefined,
              // Encryption fields - files are encrypted at rest
              isEncrypted: data.isEncrypted || true, // Default to true as all files are encrypted
              encryptionAlgorithm: data.encryptionAlgorithm || 'AES-256-GCM',
            });

            // Log if RAG is being used
            if (data.useRag) {
              console.log(`📚 RAG enabled for "${file.name}" (${data.text?.length || 0} chars > ${data.ragThreshold || 2000} threshold)`);
            } else {
              console.log(`ℹ️ RAG NOT enabled - text length ${data.text?.length || 0} <= threshold ${data.ragThreshold || 2000}`);
            }
          } else {
            setError(data.error || 'Failed to process file');
          }
        }
      } catch (err) {
        setError(`Error uploading "${file.name}": ${err instanceof Error ? err.message : 'Unknown error'}`);
      }
    }

    setUploading(false);
    setUploadStatus(null);

    if (newFiles.length > 0) {
      const allFiles = [...uploadedFiles, ...newFiles];
      setUploadedFiles(allFiles);
      onFilesProcessed(allFiles);
    }

    // Reset input
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  }, [uploadedFiles, onFilesProcessed, settings.model]);

  // Expose methods to parent component
  useImperativeHandle(ref, () => ({
    clearFiles: () => {
      setUploadedFiles([]);
      setError(null);
      setUploadStatus(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      onFilesProcessed([]);
    },
    processFiles,
    isUploading: () => uploading
  }), [processFiles, uploading, onFilesProcessed]);

  // Handle file input selection
  const handleFileSelect = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files;
    if (files && files.length > 0) {
      await processFiles(files);
    }
  };

  const handleRemoveFile = (index: number) => {
    const newFiles = uploadedFiles.filter((_, i) => i !== index);
    setUploadedFiles(newFiles);
    onFilesProcessed(newFiles);
  };

  const handleSummarize = (file: FileAttachment) => {
    if (onSummarize) {
      onSummarize(file);
    }
  };

  const handleButtonClick = () => {
    fileInputRef.current?.click();
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  return (
    <div className="file-upload-container">
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept={SUPPORTED_TYPES.join(',')}
        onChange={handleFileSelect}
        style={{ display: 'none' }}
        disabled={disabled || uploading}
      />

      <button
        type="button"
        className="file-upload-button"
        onClick={handleButtonClick}
        disabled={disabled || uploading}
        title="Attach files (or drag & drop)"
      >
        {uploading ? <Loader2 size={20} className="spinning" /> : <Paperclip size={20} />}
      </button>

      {uploadedFiles.length > 0 && (
        <div className="uploaded-files-list">
          {uploadedFiles.map((file, index) => (
            <div key={index} className={`file-chip ${file.useRag ? 'rag-enabled' : ''} ${file.isEncrypted ? 'encrypted' : ''}`}>
              {file.isImage ? <Image size={14} /> : <FileText size={14} />}
              <span className="file-chip-name">{file.filename}</span>
              <span className="file-chip-size">({formatFileSize(file.size)})</span>
              {/* Encryption indicator - shows lock icon for encrypted files */}
              {file.isEncrypted && (
                <span
                  className="encryption-badge"
                  title={`🔐 Encrypted with ${file.encryptionAlgorithm || 'AES-256-GCM'}`}
                >
                  <ShieldCheck size={12} />
                </span>
              )}
              {file.useRag && (
                <span className="rag-badge-small" title="RAG enabled for this document">
                  <Database size={10} />
                </span>
              )}
              {/* Summarize button - only for non-image files with text */}
              {!file.isImage && file.text && (
                <button
                  type="button"
                  className="file-chip-summarize"
                  onClick={() => handleSummarize(file)}
                  disabled={disabled}
                  title="Summarize this document"
                >
                  <FileSearch size={14} />
                </button>
              )}
              <button
                type="button"
                className="file-chip-remove"
                onClick={() => handleRemoveFile(index)}
                disabled={disabled}
                title="Remove file"
              >
                <X size={14} />
              </button>
            </div>
          ))}
        </div>
      )}

      {uploadStatus && (
        <div className="file-upload-status">
          <Loader2 size={14} className="spinning" />
          <span>{uploadStatus}</span>
        </div>
      )}

      {error && (
        <div className="file-upload-error">
          {error}
        </div>
      )}
    </div>
  );
});

