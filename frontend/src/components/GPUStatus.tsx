import React, { useState, useEffect, useCallback } from 'react';
import { Cpu, RefreshCw, Server, AlertCircle, CheckCircle2, HardDrive, Terminal } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { VMStatus, GPUStatusResponse } from '../types';

interface GPUStatusProps {
  isOpen: boolean;
  onClose: () => void;
}

export const GPUStatus: React.FC<GPUStatusProps> = ({ isOpen, onClose }) => {
  const { } = useAuth();
  const [vms, setVms] = useState<VMStatus[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<string | null>(null);

  const fetchGPUStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch('/api/gpu-status', {
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      if (response.ok) {
        const data: GPUStatusResponse = await response.json();
        setVms(data.vms);
        setLastUpdate(new Date(data.timestamp).toLocaleTimeString());
      } else {
        setError('Failed to fetch GPU status');
      }
    } catch (err) {
      setError('Connection error');
    } finally {
      setLoading(false);
    }
  }, [isOpen]);

  useEffect(() => {
    if (isOpen) {
      fetchGPUStatus();
      // Auto-refresh every 10 seconds
      const interval = setInterval(fetchGPUStatus, 10000);
      return () => clearInterval(interval);
    }
  }, [isOpen, fetchGPUStatus]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={onClose}>
      <div
        className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl w-full max-w-4xl max-h-[85vh] overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2">
            <Cpu className="w-5 h-5 text-blue-500" />
            <h2 className="text-lg font-semibold text-gray-900 dark:text-white">GPU Status</h2>
          </div>
          <div className="flex items-center gap-2">
            {lastUpdate && (
              <span className="text-xs text-gray-500">Updated: {lastUpdate}</span>
            )}
            <button
              onClick={fetchGPUStatus}
              disabled={loading}
              className="p-2 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={onClose}
              className="p-2 hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg transition-colors"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="p-4 overflow-y-auto max-h-[60vh]">
          {error && (
            <div className="flex items-center gap-2 p-3 bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 rounded-lg mb-4">
              <AlertCircle className="w-4 h-4" />
              <span>{error}</span>
            </div>
          )}

          <div className="space-y-4">
            {vms.map((vm, index) => (
              <VMCard key={index} vm={vm} />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

// Helper to get process type label
const getProcessTypeLabel = (type: string): { label: string; color: string } => {
  switch (type) {
    case 'C':
      return { label: 'Compute', color: 'text-blue-600 dark:text-blue-400' };
    case 'G':
      return { label: 'Graphics', color: 'text-green-600 dark:text-green-400' };
    case 'M':
      return { label: 'Mixed', color: 'text-purple-600 dark:text-purple-400' };
    default:
      return { label: type, color: 'text-gray-600 dark:text-gray-400' };
  }
};

// Helper to shorten process name for display
const shortenProcessName = (name: string): string => {
  // Get just the executable name from full path
  const parts = name.split('/');
  return parts[parts.length - 1] || name;
};

const VMCard: React.FC<{ vm: VMStatus }> = ({ vm }) => {
  return (
    <div className="border border-gray-200 dark:border-gray-700 rounded-lg p-4">
      {/* VM Header */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Server className="w-5 h-5 text-gray-500" />
          <span className="font-medium text-gray-900 dark:text-white">{vm.name}</span>
        </div>
        <div className="flex items-center gap-2">
          {vm.online ? (
            <span className="flex items-center gap-1 text-green-600 text-sm">
              <CheckCircle2 className="w-4 h-4" /> Online
            </span>
          ) : (
            <span className="flex items-center gap-1 text-red-600 text-sm">
              <AlertCircle className="w-4 h-4" /> Offline
            </span>
          )}
          {vm.version && (
            <span className="text-xs text-gray-500 bg-gray-100 dark:bg-gray-700 px-2 py-0.5 rounded">
              v{vm.version}
            </span>
          )}
        </div>
      </div>

      {/* URL */}
      <div className="text-xs text-gray-500 mb-3 font-mono">{vm.url}</div>

      {/* VRAM Usage */}
      {vm.online && (
        <>
          <div className="flex items-center gap-2 mb-2">
            <HardDrive className="w-4 h-4 text-purple-500" />
            <span className="text-sm font-medium text-gray-700 dark:text-gray-300">
              VRAM Usage: {vm.total_vram_gb} GB
            </span>
          </div>

          {/* Running Models */}
          {vm.running_models.length > 0 ? (
            <div className="space-y-2 mb-4">
              <span className="text-xs text-gray-500 uppercase tracking-wide">Running Models</span>
              {vm.running_models.map((model, idx) => (
                <div key={idx} className="flex items-center justify-between bg-gray-50 dark:bg-gray-700/50 rounded p-2">
                  <span className="text-sm font-medium text-gray-800 dark:text-gray-200">{model.name}</span>
                  <span className="text-sm text-purple-600 dark:text-purple-400">{model.vram_gb} GB</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-sm text-gray-500 italic mb-4">No models currently loaded</div>
          )}

          {/* GPU Processes (nvidia-smi style) */}
          <div className="mt-3">
            <div className="flex items-center gap-2 mb-2">
              <Terminal className="w-4 h-4 text-orange-500" />
              <span className="text-xs text-gray-500 uppercase tracking-wide">GPU Processes (nvidia-smi)</span>
            </div>

            {vm.gpu_processes_error ? (
              <div className="text-xs text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-900/20 px-2 py-1 rounded">
                SSH: {vm.gpu_processes_error}
              </div>
            ) : vm.gpu_processes && vm.gpu_processes.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono">
                  <thead>
                    <tr className="bg-gray-100 dark:bg-gray-700 text-left">
                      <th className="px-2 py-1.5 text-gray-600 dark:text-gray-300">GPU</th>
                      <th className="px-2 py-1.5 text-gray-600 dark:text-gray-300">GI</th>
                      <th className="px-2 py-1.5 text-gray-600 dark:text-gray-300">CI</th>
                      <th className="px-2 py-1.5 text-gray-600 dark:text-gray-300">PID</th>
                      <th className="px-2 py-1.5 text-gray-600 dark:text-gray-300">Type</th>
                      <th className="px-2 py-1.5 text-gray-600 dark:text-gray-300">Process</th>
                      <th className="px-2 py-1.5 text-gray-600 dark:text-gray-300 text-right">GPU Mem</th>
                    </tr>
                  </thead>
                  <tbody>
                    {vm.gpu_processes.map((proc, idx) => {
                      const typeInfo = getProcessTypeLabel(proc.type);
                      return (
                        <tr key={idx} className="border-b border-gray-100 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-700/50">
                          <td className="px-2 py-1.5 text-gray-800 dark:text-gray-200">{proc.gpu}</td>
                          <td className="px-2 py-1.5 text-gray-500">{proc.gi_id}</td>
                          <td className="px-2 py-1.5 text-gray-500">{proc.ci_id}</td>
                          <td className="px-2 py-1.5 text-gray-800 dark:text-gray-200">{proc.pid}</td>
                          <td className={`px-2 py-1.5 font-medium ${typeInfo.color}`}>{typeInfo.label}</td>
                          <td className="px-2 py-1.5 text-gray-700 dark:text-gray-300 max-w-[200px] truncate" title={proc.process_name}>
                            {shortenProcessName(proc.process_name)}
                          </td>
                          <td className="px-2 py-1.5 text-orange-600 dark:text-orange-400 text-right font-medium">
                            {proc.gpu_memory_mb} MiB
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="text-xs text-gray-500 italic">No GPU processes detected</div>
            )}
          </div>
        </>
      )}
    </div>
  );
};

export default GPUStatus;

