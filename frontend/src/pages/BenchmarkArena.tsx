import React, { useEffect, useState } from 'react';
import { Award, Download, Eye, FileJson, FileText, Package } from 'lucide-react';
import { api, triggerArtifactDownload } from '../services/api';
import type { BenchmarkTask, ExportArtifact } from '../types/studio';
import { DifficultyBadge, SectionHeader, StatusBadge } from '../components/StatusBadges';

export function BenchmarkArena({ tasks }: { tasks: BenchmarkTask[] }) {
  const [exportsList, setExportsList] = useState<ExportArtifact[]>([]);
  const [bundlePreview, setBundlePreview] = useState<string>('');
  const [busyId, setBusyId] = useState('');

  const loadExports = async () => {
    const data = await api.listExports();
    setExportsList(data);
  };

  useEffect(() => {
    loadExports();
  }, []);

  const handleExport = async (taskId: string, format: 'json' | 'zip' | 'markdown') => {
    setBusyId(`${taskId}-${format}`);
    try {
      const created = await api.exportTask(taskId, format);
      await loadExports();
      await triggerArtifactDownload(created.download_url, created.file_name);
    } finally {
      setBusyId('');
    }
  };

  const handlePreview = async (taskId: string) => {
    const bundle = await api.getTaskBundle(taskId);
    setBundlePreview(JSON.stringify(bundle, null, 2));
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Benchmark Arena"
        subtitle="Compare validated tasks and export reproducible benchmark packages in JSON, ZIP, and Markdown."
      />

      <div className="glass-card rounded-2xl p-5 overflow-x-auto">
        <h3 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
          <Award className="h-4 w-4 text-amber-400" /> Benchmark Task Matrix
        </h3>
        {tasks.length === 0 ? (
          <p className="text-xs text-slate-400">No tasks generated yet.</p>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2.5 pr-4">Task</th>
                <th className="py-2.5 pr-4">Difficulty</th>
                <th className="py-2.5 pr-4">Validation</th>
                <th className="py-2.5 pr-4">Quality</th>
                <th className="py-2.5 text-right">Export Package</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {tasks.map((t) => (
                <tr key={t.id} className="hover:bg-slate-900/40">
                  <td className="py-3 pr-4 font-medium text-white max-w-md">{t.title}</td>
                  <td className="py-3 pr-4">
                    <DifficultyBadge difficulty={t.difficulty} />
                  </td>
                  <td className="py-3 pr-4">
                    <StatusBadge status={t.validation_status || t.status} />
                  </td>
                  <td className="py-3 pr-4 font-mono text-amber-300">{t.quality_score ?? '—'}/100</td>
                  <td className="py-3 text-right space-x-1.5 whitespace-nowrap">
                    <button
                      onClick={() => handlePreview(t.id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700"
                    >
                      <Eye className="h-3 w-3" /> Preview
                    </button>
                    <button
                      onClick={() => handleExport(t.id, 'json')}
                      disabled={busyId === `${t.id}-json`}
                      className="inline-flex items-center gap-1 rounded-lg bg-blue-600/20 border border-blue-500/30 px-2.5 py-1 text-blue-200 hover:bg-blue-600/30"
                    >
                      <FileJson className="h-3 w-3" /> JSON
                    </button>
                    <button
                      onClick={() => handleExport(t.id, 'zip')}
                      disabled={busyId === `${t.id}-zip`}
                      className="inline-flex items-center gap-1 rounded-lg bg-violet-600/20 border border-violet-500/30 px-2.5 py-1 text-violet-200 hover:bg-violet-600/30"
                    >
                      <Package className="h-3 w-3" /> ZIP
                    </button>
                    <button
                      onClick={() => handleExport(t.id, 'markdown')}
                      disabled={busyId === `${t.id}-markdown`}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600/20 border border-emerald-500/30 px-2.5 py-1 text-emerald-200 hover:bg-emerald-600/30"
                    >
                      <FileText className="h-3 w-3" /> MD
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {bundlePreview && (
        <div className="glass-card rounded-2xl p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-white">Reproducible Bundle JSON Preview</h3>
            <button onClick={() => setBundlePreview('')} className="text-xs text-slate-400 hover:text-white">
              Close
            </button>
          </div>
          <pre className="rounded-xl bg-slate-950 border border-slate-800 p-4 text-[11px] font-mono text-cyan-200 max-h-80 overflow-auto">
            {bundlePreview}
          </pre>
        </div>
      )}

      <div className="glass-card rounded-2xl p-5">
        <h3 className="text-sm font-semibold text-white mb-3">Exported Benchmark Artifacts ({exportsList.length})</h3>
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {exportsList.map((ex) => (
            <div
              key={ex.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-900/70 border border-slate-800 px-3.5 py-2.5 text-xs"
            >
              <div>
                <span className="font-mono text-white">{ex.file_name}</span>
                <span className="ml-3 text-slate-500 font-mono">SHA256: {ex.checksum_sha256.slice(0, 12)}...</span>
              </div>
              <div className="flex items-center gap-3">
                <span className="uppercase text-cyan-300">{ex.export_format}</span>
                <span className="text-slate-400">{(ex.size_bytes / 1024).toFixed(1)} KB</span>
                <button
                  onClick={() => triggerArtifactDownload(ex.download_url, ex.file_name)}
                  className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1 text-slate-200 hover:text-white"
                >
                  <Download className="h-3 w-3" /> Download
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
