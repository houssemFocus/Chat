import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Upload, Trash2, RefreshCw, Play, FileText, CheckCircle2,
  Clock, AlertCircle, Database, Server, Wifi, WifiOff, X
} from 'lucide-react';
import { RagJuridiqueFile, RagJuridiqueStatus, RagPreprocessingStatus } from '../types';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString('fr-FR', {
      day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

// ---------------------------------------------------------------------------
// File status chip
// ---------------------------------------------------------------------------
const StatusChip: React.FC<{ status: string }> = ({ status }) => {
  const map: Record<string, { icon: React.ReactNode; label: string; cls: string }> = {
    processed: { icon: <CheckCircle2 size={12} />, label: 'Indexé', cls: 'ok' },
    uploaded:  { icon: <Clock size={12} />,         label: 'En attente', cls: 'warn' },
    error:     { icon: <AlertCircle size={12} />,   label: 'Erreur', cls: 'err' },
  };
  const def = map[status] || { icon: <Clock size={12} />, label: status, cls: 'warn' };
  return (
    <span className={`rag-admin-status-chip ${def.cls}`}>
      {def.icon}{def.label}
    </span>
  );
};

// ---------------------------------------------------------------------------
// Progress bar
// ---------------------------------------------------------------------------
const ProgressBar: React.FC<{ value: number; status: string }> = ({ value, status }) => (
  <div className="rag-progress-wrap">
    <div
      className={`rag-progress-bar ${status === 'complete' ? 'complete' : status === 'error' ? 'error' : 'running'}`}
      style={{ width: `${Math.max(0, Math.min(100, value))}%` }}
    />
  </div>
);

// ---------------------------------------------------------------------------
// System status panel
// ---------------------------------------------------------------------------
const SystemStatusPanel: React.FC<{ status: RagJuridiqueStatus | null; loading: boolean }> = ({ status, loading }) => (
  <div className="rag-admin-system-status">
    <h3><Server size={16} /> Statut du système</h3>
    {loading ? (
      <div className="rag-admin-loading"><RefreshCw size={14} className="rag-spin" /> Connexion…</div>
    ) : status ? (
      <div className="rag-admin-status-grid">
        <div className={`rag-admin-status-item ${status.neo4j_connected ? 'ok' : 'err'}`}>
          {status.neo4j_connected ? <Wifi size={14} /> : <WifiOff size={14} />}
          <span>Neo4j</span>
        </div>
        <div className="rag-admin-status-item ok">
          <Database size={14} />
          <span>Milvus</span>
        </div>
        <div className="rag-admin-status-item neutral">
          <FileText size={14} />
          <span>{status.files_count} documents</span>
        </div>
        <div className="rag-admin-status-item neutral">
          <Server size={14} />
          <span>{status.llm_binding.toUpperCase()} · {status.llm_model.split('/').pop()}</span>
        </div>
      </div>
    ) : (
      <div className="rag-admin-loading err">
        <WifiOff size={14} /> Backend RAG inaccessible
      </div>
    )}
  </div>
);

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------
export const RagJuridiqueAdmin: React.FC = () => {
  const [files, setFiles] = useState<RagJuridiqueFile[]>([]);
  const [systemStatus, setSystemStatus] = useState<RagJuridiqueStatus | null>(null);
  const [prepStatus, setPrepStatus] = useState<RagPreprocessingStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [filesLoading, setFilesLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [ingesting, setIngesting] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [notification, setNotification] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // ── Notifications ──────────────────────────────────────────────────────
  const notify = (type: 'ok' | 'err', msg: string) => {
    setNotification({ type, msg });
    setTimeout(() => setNotification(null), 4000);
  };

  // ── Fetch system status ────────────────────────────────────────────────
  const fetchSystemStatus = useCallback(async () => {
    setStatusLoading(true);
    try {
      const res = await fetch('/api/rag-juridique/status', { credentials: 'include' });
      if (res.ok) setSystemStatus(await res.json());
    } catch { /* silent */ }
    finally { setStatusLoading(false); }
  }, []);

  // ── Fetch files ────────────────────────────────────────────────────────
  const fetchFiles = useCallback(async () => {
    setFilesLoading(true);
    try {
      const res = await fetch('/api/rag-juridique/admin/files', { credentials: 'include' });
      if (res.ok) {
        const data = await res.json();
        setFiles(data.files || []);
      }
    } catch { /* silent */ }
    finally { setFilesLoading(false); }
  }, []);

  // ── Fetch preprocessing status ─────────────────────────────────────────
  const fetchPrepStatus = useCallback(async () => {
    try {
      const res = await fetch('/api/rag-juridique/admin/preprocess/status', { credentials: 'include' });
      if (res.ok) {
        const data: RagPreprocessingStatus = await res.json();
        setPrepStatus(data);
        if (data.status === 'complete' || data.status === 'error') {
          setIngesting(false);
          if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
          if (data.status === 'complete') {
            notify('ok', `Ingestion terminée — ${data.files_processed}/${data.total_files} fichiers traités`);
            await fetchFiles();
            await fetchSystemStatus();
          } else {
            notify('err', `Erreur lors de l'ingestion: ${data.message}`);
          }
        }
      }
    } catch { /* silent */ }
  }, [fetchFiles, fetchSystemStatus]);

  useEffect(() => {
    fetchSystemStatus();
    fetchFiles();
    fetchPrepStatus();
    return () => { if (pollRef.current) clearInterval(pollRef.current); };
  }, [fetchSystemStatus, fetchFiles, fetchPrepStatus]);

  // ── Upload ─────────────────────────────────────────────────────────────
  const handleUpload = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;

    setUploading(true);
    let success = 0;
    let fail = 0;

    for (const file of Array.from(fileList)) {
      const ext = file.name.split('.').pop()?.toLowerCase() || '';
      if (!['pdf', 'txt', 'md'].includes(ext)) {
        notify('err', `Type non supporté: ${file.name} (PDF, TXT, MD uniquement)`);
        fail++;
        continue;
      }
      const formData = new FormData();
      formData.append('file', file);
      try {
        const res = await fetch('/api/rag-juridique/admin/upload', {
          method: 'POST',
          credentials: 'include',
          body: formData,
        });
        if (res.ok) {
          success++;
        } else {
          const err = await res.json();
          notify('err', `Échec upload ${file.name}: ${err.error || 'Erreur inconnue'}`);
          fail++;
        }
      } catch (e) {
        notify('err', `Erreur réseau: ${file.name}`);
        fail++;
      }
    }

    setUploading(false);
    if (success > 0) {
      notify('ok', `${success} fichier(s) uploadé(s) avec succès`);
      await fetchFiles();
    }
  };

  // ── Delete file ────────────────────────────────────────────────────────
  const handleDelete = async (fileId: string, fileName: string) => {
    if (!confirm(`Supprimer "${fileName}" ?`)) return;
    try {
      const res = await fetch(`/api/rag-juridique/admin/files/${fileId}`, {
        method: 'DELETE',
        credentials: 'include',
      });
      if (res.ok) {
        notify('ok', `"${fileName}" supprimé`);
        setFiles(prev => prev.filter(f => f.id !== fileId));
      } else {
        const err = await res.json();
        notify('err', err.error || 'Suppression échouée');
      }
    } catch {
      notify('err', 'Erreur réseau lors de la suppression');
    }
  };

  // ── Start ingestion ────────────────────────────────────────────────────
  const handleStartIngestion = async () => {
    if (ingesting) return;
    const pending = files.filter(f => f.status !== 'processed');
    if (pending.length === 0) {
      notify('ok', 'Tous les fichiers sont déjà indexés');
      return;
    }
    try {
      const res = await fetch('/api/rag-juridique/admin/preprocess', {
        method: 'POST',
        credentials: 'include',
      });
      if (!res.ok) {
        const err = await res.json();
        notify('err', err.error || "Démarrage de l'ingestion échoué");
        return;
      }
      setIngesting(true);
      notify('ok', "Ingestion démarrée — LightRAG indexe dans Neo4j + Milvus…");
      // Start polling
      pollRef.current = setInterval(fetchPrepStatus, 3000);
    } catch {
      notify('err', "Erreur réseau lors du démarrage de l'ingestion");
    }
  };

  // ── Drag & Drop ────────────────────────────────────────────────────────
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    handleUpload(e.dataTransfer.files);
  };

  // ── Clear All Data ──────────────────────────────────────────────────────
  const handleClearAllData = async () => {
    if (!confirm(`ATTENTION : Êtes-vous sûr de vouloir supprimer toutes les données RAG (documents, vector store, graph) ? Cette action est irréversible.`)) return;
    try {
      const res = await fetch('/api/rag-juridique/admin/clear-all', {
        method: 'DELETE',
        credentials: 'include',
      });
      if (res.ok) {
        notify('ok', `Toutes les données ont été supprimées.`);
        setFiles([]);
        await fetchSystemStatus();
        await fetchPrepStatus();
      } else {
        const err = await res.json();
        notify('err', err.error || 'Suppression échouée');
      }
    } catch {
      notify('err', 'Erreur réseau lors de la suppression');
    }
  };

  const pendingCount = files.filter(f => f.status !== 'processed').length;

  return (
    <div className="rag-admin-container">
      {/* Notification toast */}
      {notification && (
        <div className={`rag-admin-toast ${notification.type}`}>
          {notification.type === 'ok' ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />}
          <span>{notification.msg}</span>
          <button onClick={() => setNotification(null)}><X size={14} /></button>
        </div>
      )}

      {/* Header */}
      <div className="rag-admin-header">
        <div className="rag-admin-title">
          <span className="rag-admin-icon">🗂️</span>
          <div>
            <h2>Administration — RAG Juridique</h2>
          </div>
        </div>
        <button className="rag-admin-refresh-btn" onClick={() => { fetchSystemStatus(); fetchFiles(); fetchPrepStatus(); }}>
          <RefreshCw size={16} />
          Actualiser
        </button>
      </div>

      <div className="rag-admin-body">
        {/* Left column: system status + ingestion */}
        <div className="rag-admin-sidebar">
          <SystemStatusPanel status={systemStatus} loading={statusLoading} />

          {/* Ingestion control */}
          <div className="rag-admin-ingestion-card">
            <h3><Play size={16} /> Ingestion</h3>
            <p className="rag-admin-ingestion-desc">
              {files.length === 0
                ? "Aucun document à indexer"
                : pendingCount > 0
                  ? `${pendingCount} fichier(s) en attente d'indexation`
                  : 'Tous les fichiers sont indexés'}
            </p>

            {prepStatus && (ingesting || prepStatus.status === 'processing') && (
              <div className="rag-admin-prep-status">
                <ProgressBar value={prepStatus.progress} status={prepStatus.status} />
                <p className="rag-admin-prep-msg">
                  {prepStatus.message} ({prepStatus.files_processed}/{prepStatus.total_files})
                </p>
                <div className="rag-admin-logs">
                  {prepStatus.logs.slice(-8).map((log, i) => (
                    <div key={i} className="rag-admin-log-line">{log}</div>
                  ))}
                </div>
              </div>
            )}

            {prepStatus?.status === 'complete' && !ingesting && (
              <div className="rag-admin-prep-complete">
                <CheckCircle2 size={16} /> Ingestion terminée avec succès
              </div>
            )}

            <button
              className={`rag-admin-ingest-btn ${ingesting ? 'running' : ''} ${pendingCount === 0 ? 'done' : ''}`}
              onClick={handleStartIngestion}
              disabled={ingesting || pendingCount === 0}
            >
              {ingesting ? (
                <><RefreshCw size={16} className="rag-spin" /> Indexation en cours…</>
              ) : files.length === 0 ? (
                <><CheckCircle2 size={16} /> Aucun document</>
              ) : pendingCount === 0 ? (
                <><CheckCircle2 size={16} /> Tout est indexé</>
              ) : (
                <><Play size={16} /> Lancer l'ingestion ({pendingCount})</>
              )}
            </button>
            <div style={{ marginTop: '1rem', borderTop: '1px solid #333', paddingTop: '1rem' }}>
              <button 
                className="rag-admin-ingest-btn" 
                style={{ backgroundColor: '#cc3333', borderColor: '#ff4444' }}
                onClick={handleClearAllData}
                disabled={ingesting}
              >
                <Trash2 size={16} /> Nettoyer toutes les données
              </button>
            </div>
          </div>
        </div>

        {/* Right column: upload + file list */}
        <div className="rag-admin-main">
          {/* Drop zone */}
          <div
            className={`rag-admin-dropzone ${dragOver ? 'active' : ''} ${uploading ? 'uploading' : ''}`}
            onClick={() => fileInputRef.current?.click()}
            onDrop={handleDrop}
            onDragOver={e => { e.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
          >
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.txt,.md"
              style={{ display: 'none' }}
              onChange={e => handleUpload(e.target.files)}
            />
            {uploading ? (
              <><RefreshCw size={28} className="rag-spin" /><p>Upload en cours…</p></>
            ) : (
              <>
                <Upload size={28} />
                <p>Glissez vos fichiers ici ou <strong>cliquez pour parcourir</strong></p>
                <span className="rag-admin-dropzone-hint">PDF · TXT · MD (50 MB max)</span>
              </>
            )}
          </div>

          {/* File list */}
          <div className="rag-admin-file-list">
            <div className="rag-admin-file-list-header">
              <h3>
                <FileText size={16} />
                Documents ({files.length})
              </h3>
            </div>

            {filesLoading ? (
              <div className="rag-admin-loading"><RefreshCw size={14} className="rag-spin" /> Chargement…</div>
            ) : files.length === 0 ? (
              <div className="rag-admin-empty">
                <FileText size={32} />
                <p>Aucun document uploadé</p>
                <span>Commencez par uploader des fichiers PDF, TXT ou MD</span>
              </div>
            ) : (
              <div className="rag-admin-file-table">
                <div className="rag-admin-file-table-header">
                  <span>Nom</span>
                  <span>Taille</span>
                  <span>Uploadé le</span>
                  <span>Statut</span>
                  <span></span>
                </div>
                {files.map(file => (
                  <div key={file.id} className="rag-admin-file-row">
                    <span className="rag-admin-file-name">
                      <FileText size={14} />
                      {file.name}
                    </span>
                    <span className="rag-admin-file-size">{formatSize(file.size)}</span>
                    <span className="rag-admin-file-date">{formatDate(file.uploaded_at)}</span>
                    <span><StatusChip status={file.status} /></span>
                    <span>
                      <button
                        className="rag-admin-delete-btn"
                        onClick={() => handleDelete(file.id, file.name)}
                        title="Supprimer"
                        disabled={ingesting}
                      >
                        <Trash2 size={14} />
                      </button>
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
