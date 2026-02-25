import React, { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { useNotification } from '../contexts/NotificationContext';
import { useTranslation } from '../i18n';
import {
  FileText,
  Image as ImageIcon,
  Eye,
  X,
  Download,
  File,
  FileSpreadsheet,
  Presentation,
  FileCode,
  Folder,
  FolderOpen,
  Trash2
} from 'lucide-react';
import '../styles/FileManager.css';

interface FileItem {
  id: number;
  filename: string;
  original_filename: string;
  file_size: number;
  file_type: string;
  mime_type: string;
  is_image: boolean;
  created_at: string;
  conversation_id: string | null;
}

interface FileManagerProps {
  conversationId?: string;
  onClose?: () => void;
}

export const FileManager: React.FC<FileManagerProps> = ({ conversationId, onClose }) => {
  const { } = useAuth();
  const { confirm, error: showError } = useNotification();
  const { t } = useTranslation();
  const [files, setFiles] = useState<FileItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [viewingFile, setViewingFile] = useState<FileItem | null>(null);
  const [fileContent, setFileContent] = useState<any>(null);
  const [groupBy, setGroupBy] = useState<'none' | 'type' | 'date'>('type');
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set());

  // Cleanup blob URL when closing viewer
  const closeViewer = () => {
    if (fileContent?.url) {
      window.URL.revokeObjectURL(fileContent.url);
    }
    setViewingFile(null);
    setFileContent(null);
  };

  useEffect(() => {
    loadFiles();
  }, [conversationId]);

  const loadFiles = async () => {

    try {
      setLoading(true);
      const url = conversationId
        ? `/api/files?conversation_id=${conversationId}`
        : '/api/files';

      const response = await fetch(url, {
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (response.ok) {
        const data = await response.json();
        setFiles(data.files || []);
      }
    } catch (error) {
      console.error('Error loading files:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleView = async (file: FileItem) => {

    try {
      setLoading(true);

      // Create a URL for viewing the file
      const url = `/api/files/${file.id}/view`;

      // For viewing, we'll create a blob URL from the response
      const response = await fetch(url, {
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (response.ok) {
        // Get the blob with the correct MIME type from the response
        const blob = await response.blob();

        // Create a new blob with the correct MIME type if needed
        const mimeType = response.headers.get('Content-Type') || file.mime_type || 'application/octet-stream';
        const typedBlob = new Blob([blob], { type: mimeType });
        const blobUrl = window.URL.createObjectURL(typedBlob);

        setFileContent({
          type: file.is_image ? 'image' : 'document',
          url: blobUrl,
          mime_type: mimeType,
          file_type: file.file_type
        });
        setViewingFile(file);
      } else {
        console.error('Failed to load file:', response.status, response.statusText);
      }
    } catch (error) {
      console.error('Error viewing file:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async (file: FileItem) => {

    try {
      const response = await fetch(`/api/files/${file.id}`, {
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = file.original_filename;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
      }
    } catch (error) {
      console.error('Error downloading file:', error);
    }
  };

  const handleDelete = async (file: FileItem) => {

    const confirmed = await confirm({
      title: t.deleteFile,
      message: `${t.deleteFileMessage.replace('this file', `"${file.original_filename}"`)}`,
      confirmText: t.delete,
      cancelText: t.cancel,
      variant: 'danger',
    });

    if (!confirmed) {
      return;
    }

    try {
      setLoading(true);
      const response = await fetch(`/api/files/${file.id}`, {
        method: 'DELETE',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (response.ok) {
        // Remove file from list
        setFiles(prevFiles => prevFiles.filter(f => f.id !== file.id));
      } else {
        const data = await response.json();
        showError(`Failed to delete file: ${data.error || 'Unknown error'}`);
      }
    } catch (error) {
      console.error('Error deleting file:', error);
      showError('Failed to delete file');
    } finally {
      setLoading(false);
    }
  };

  const isViewable = (file: FileItem): boolean => {
    // Images and common document types are viewable
    const viewableTypes = ['.pdf', '.txt', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.csv'];
    return file.is_image || viewableTypes.includes(file.file_type);
  };

  const getFileIcon = (file: FileItem) => {
    if (file.is_image) return <ImageIcon size={24} />;

    switch (file.file_type) {
      case '.pdf':
        return <FileText size={24} />;
      case '.xlsx':
      case '.xls':
      case '.csv':
        return <FileSpreadsheet size={24} />;
      case '.pptx':
      case '.ppt':
        return <Presentation size={24} />;
      case '.docx':
      case '.doc':
        return <FileText size={24} />;
      case '.txt':
        return <FileCode size={24} />;
      default:
        return <File size={24} />;
    }
  };

  const getFileTypeLabel = (fileType: string): string => {
    const labels: { [key: string]: string } = {
      '.pdf': t.pdfDocuments,
      '.docx': t.wordDocuments,
      '.doc': t.wordDocuments,
      '.xlsx': t.excelSpreadsheets,
      '.xls': t.excelSpreadsheets,
      '.csv': t.csvFiles,
      '.pptx': t.powerPointPresentations,
      '.ppt': t.powerPointPresentations,
      '.txt': t.textFiles,
      '.png': t.images,
      '.jpg': t.images,
      '.jpeg': t.images,
      '.gif': t.images,
      '.webp': t.images,
    };
    return labels[fileType] || t.otherFiles;
  };

  const groupFiles = () => {
    if (groupBy === 'none') {
      return { [t.allFiles]: files };
    }

    if (groupBy === 'type') {
      const grouped: { [key: string]: FileItem[] } = {};
      files.forEach(file => {
        const label = file.is_image ? t.images : getFileTypeLabel(file.file_type);
        if (!grouped[label]) {
          grouped[label] = [];
        }
        grouped[label].push(file);
      });
      return grouped;
    }

    if (groupBy === 'date') {
      const grouped: { [key: string]: FileItem[] } = {
        [t.today]: [],
        [t.thisWeek]: [],
        [t.thisMonth]: [],
        [t.older]: []
      };

      const now = new Date();
      files.forEach(file => {
        const fileDate = new Date(file.created_at);
        const diffDays = Math.floor((now.getTime() - fileDate.getTime()) / 86400000);

        if (diffDays === 0) {
          grouped[t.today].push(file);
        } else if (diffDays < 7) {
          grouped[t.thisWeek].push(file);
        } else if (diffDays < 30) {
          grouped[t.thisMonth].push(file);
        } else {
          grouped[t.older].push(file);
        }
      });

      // Remove empty groups
      Object.keys(grouped).forEach(key => {
        if (grouped[key].length === 0) {
          delete grouped[key];
        }
      });

      return grouped;
    }

    return { [t.allFiles]: files };
  };

  const toggleGroup = (groupName: string) => {
    const newExpanded = new Set(expandedGroups);
    if (newExpanded.has(groupName)) {
      newExpanded.delete(groupName);
    } else {
      newExpanded.add(groupName);
    }
    setExpandedGroups(newExpanded);
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  const formatDate = (dateString: string): string => {
    const date = new Date(dateString);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays < 7) return `${diffDays}d ago`;
    return date.toLocaleDateString();
  };

  const groupedFiles = groupFiles();

  // Initialize expanded groups on mount
  useEffect(() => {
    if (groupBy !== 'none') {
      setExpandedGroups(new Set(Object.keys(groupedFiles)));
    }
  }, [groupBy, files]);

  return (
    <div className="file-manager">
      <div className="file-manager-header">
        <h2>{conversationId ? t.discussionFiles : t.allFiles}</h2>
        <div className="header-actions">
          <select
            value={groupBy}
            onChange={(e) => setGroupBy(e.target.value as 'none' | 'type' | 'date')}
            className="group-selector"
          >
            <option value="none">{t.noGrouping}</option>
            <option value="type">{t.groupByType}</option>
            <option value="date">{t.groupByDate}</option>
          </select>
          {onClose && (
            <button onClick={onClose} className="close-button">
              <X size={20} />
            </button>
          )}
        </div>
      </div>

      {loading && <div className="loading">{t.loadingFiles}</div>}

      <div className="file-list">
        {files.length === 0 && !loading && (
          <div className="no-files">{t.noFilesYet}</div>
        )}

        {Object.entries(groupedFiles).map(([groupName, groupFiles]) => (
          <div key={groupName} className="file-group">
            {groupBy !== 'none' && (
              <div
                className="group-header"
                onClick={() => toggleGroup(groupName)}
              >
                {expandedGroups.has(groupName) ? (
                  <FolderOpen size={18} />
                ) : (
                  <Folder size={18} />
                )}
                <span className="group-name">{groupName}</span>
                <span className="group-count">({groupFiles.length})</span>
              </div>
            )}

            {(groupBy === 'none' || expandedGroups.has(groupName)) && (
              <div className="group-files">
                {groupFiles.map(file => (
                  <div key={file.id} className="file-item">
                    <div className="file-icon">
                      {getFileIcon(file)}
                    </div>
                    <div className="file-info">
                      <div className="file-name">{file.original_filename}</div>
                      <div className="file-meta">
                        {formatFileSize(file.file_size)} • {formatDate(file.created_at)}
                      </div>
                    </div>
                    <div className="file-actions">
                      {isViewable(file) && (
                        <button
                          onClick={() => handleView(file)}
                          className="action-button view-button"
                          title={t.view}
                        >
                          <Eye size={18} />
                        </button>
                      )}
                      <button
                        onClick={() => handleDownload(file)}
                        className="action-button download-button"
                        title={t.download}
                      >
                        <Download size={18} />
                      </button>
                      <button
                        onClick={() => handleDelete(file)}
                        className="action-button delete-button"
                        title={t.delete}
                      >
                        <Trash2 size={18} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {viewingFile && fileContent && (
        <div className="file-viewer-modal" onClick={closeViewer}>
          <div className="file-viewer-content" onClick={(e) => e.stopPropagation()}>
            <div className="file-viewer-header">
              <div className="viewer-header-left">
                <div className="viewer-file-icon">
                  {getFileIcon(viewingFile)}
                </div>
                <div>
                  <h3>{viewingFile.original_filename}</h3>
                  <div className="viewer-file-meta">
                    {formatFileSize(viewingFile.file_size)} • {viewingFile.file_type}
                  </div>
                </div>
              </div>
              <div className="viewer-header-actions">
                <button
                  onClick={() => handleDownload(viewingFile)}
                  className="viewer-action-button"
                  title={t.download}
                >
                  <Download size={20} />
                </button>
                <button
                  onClick={closeViewer}
                  className="viewer-action-button"
                  title={t.close}
                >
                  <X size={20} />
                </button>
              </div>
            </div>
            <div className="file-viewer-body">
              {fileContent.type === 'image' && (
                <div className="image-viewer">
                  <img
                    src={fileContent.url}
                    alt={viewingFile.original_filename}
                  />
                </div>
              )}
              {fileContent.type === 'document' && (
                <div className="document-viewer">
                  {viewingFile.file_type === '.pdf' ? (
                    <iframe
                      src={fileContent.url}
                      title={viewingFile.original_filename}
                      className="pdf-viewer"
                    />
                  ) : ['.txt', '.csv', '.log', '.md', '.json', '.xml', '.html', '.css', '.js'].includes(viewingFile.file_type) ? (
                    <iframe
                      src={fileContent.url}
                      title={viewingFile.original_filename}
                      className="text-viewer"
                    />
                  ) : ['.docx', '.doc'].includes(viewingFile.file_type) ? (
                    <div className="office-preview">
                      <div className="office-preview-icon">
                        <FileText size={80} />
                      </div>
                      <h3>{t.wordDocument}</h3>
                      <p className="office-preview-filename">{viewingFile.original_filename}</p>
                      <p className="office-preview-info">
                        {t.cannotPreviewWord}
                      </p>
                      <button
                        onClick={() => handleDownload(viewingFile)}
                        className="download-button-large"
                      >
                        <Download size={20} />
                        {t.downloadDocument}
                      </button>
                    </div>
                  ) : ['.xlsx', '.xls'].includes(viewingFile.file_type) ? (
                    <div className="office-preview">
                      <div className="office-preview-icon">
                        <FileSpreadsheet size={80} />
                      </div>
                      <h3>{t.excelSpreadsheet}</h3>
                      <p className="office-preview-filename">{viewingFile.original_filename}</p>
                      <p className="office-preview-info">
                        {t.cannotPreviewExcel}
                      </p>
                      <button
                        onClick={() => handleDownload(viewingFile)}
                        className="download-button-large"
                      >
                        <Download size={20} />
                        {t.downloadSpreadsheet}
                      </button>
                    </div>
                  ) : ['.pptx', '.ppt'].includes(viewingFile.file_type) ? (
                    <div className="office-preview">
                      <div className="office-preview-icon">
                        <FileText size={80} />
                      </div>
                      <h3>{t.powerPointPresentation}</h3>
                      <p className="office-preview-filename">{viewingFile.original_filename}</p>
                      <p className="office-preview-info">
                        {t.cannotPreviewPowerPoint}
                      </p>
                      <button
                        onClick={() => handleDownload(viewingFile)}
                        className="download-button-large"
                      >
                        <Download size={20} />
                        {t.downloadPresentation}
                      </button>
                    </div>
                  ) : (
                    <div className="unsupported-viewer">
                      <p>{t.previewNotAvailable}</p>
                      <button
                        onClick={() => handleDownload(viewingFile)}
                        className="download-button-large"
                      >
                        <Download size={20} />
                        {t.downloadToView}
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

