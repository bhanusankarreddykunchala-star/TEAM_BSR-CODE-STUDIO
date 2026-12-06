import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileArchive, GitBranch, PlayCircle, Sparkles, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import type { Repository } from '../types/studio';
import { SectionHeader, StatusBadge } from '../components/StatusBadges';

interface Props {
  repos: Repository[];
  onRefresh: () => Promise<void>;
  onSelectRepo: (id: string) => void;
}

export function RepositoryImport({ repos, onRefresh, onSelectRepo }: Props) {
  const navigate = useNavigate();
  const [gitUrl, setGitUrl] = useState('');
  const [branch, setBranch] = useState('');
  const [customName, setCustomName] = useState('');
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const handleGitImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!gitUrl.trim()) return;
    setLoading(true);
    setMessage(null);
    try {
      const res = await api.importGitHub({
        url: gitUrl.trim(),
        branch: branch.trim() || undefined,
        name: customName.trim() || undefined,
      });
      await onRefresh();
      onSelectRepo(res.repository.id);
      setGitUrl('');
      setBranch('');
      setCustomName('');
      setMessage({ type: 'ok', text: `Cloned & analyzed '${res.repository.name}' (${res.repository.total_files} files).` });
    } catch (err) {
      setMessage({ type: 'err', text: err instanceof Error ? err.message : 'GitHub import failed.' });
    } finally {
      setLoading(false);
    }
  };

  const handleZipImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!zipFile) return;
    setLoading(true);
    setMessage(null);
    try {
      const res = await api.importZip(zipFile);
      await onRefresh();
      onSelectRepo(res.repository.id);
      setZipFile(null);
      setMessage({ type: 'ok', text: `Extracted & analyzed '${res.repository.name}' (${res.repository.total_files} files).` });
    } catch (err) {
      setMessage({ type: 'err', text: err instanceof Error ? err.message : 'ZIP import failed.' });
    } finally {
      setLoading(false);
    }
  };

  const handleSampleImport = async () => {
    setLoading(true);
    setMessage(null);
    try {
      const res = await api.importSample('taskflow_engine');
      await onRefresh();
      onSelectRepo(res.repository.id);
      setMessage({ type: 'ok', text: `Imported built-in repository '${res.repository.name}'.` });
    } catch (err) {
      setMessage({ type: 'err', text: err instanceof Error ? err.message : 'Sample import failed.' });
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    await api.deleteRepository(id);
    await onRefresh();
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Repository Import"
        subtitle="Connect public GitHub repositories, upload ZIP archives, or launch the built-in TaskFlow Engine."
      />

      {message && (
        <div
          className={`rounded-xl border px-4 py-3 text-xs ${
            message.type === 'ok'
              ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
              : 'border-rose-500/30 bg-rose-500/10 text-rose-200'
          }`}
        >
          {message.text}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <form onSubmit={handleGitImport} className="glass-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <GitBranch className="h-4 w-4 text-cyan-400" />
            Import from GitHub
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">HTTPS Repository URL</label>
            <input
              type="url"
              required
              placeholder="https://github.com/psf/requests"
              value={gitUrl}
              onChange={(e) => setGitUrl(e.target.value)}
              className="w-full rounded-xl bg-slate-900/90 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Branch (optional)</label>
              <input
                type="text"
                placeholder="main"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="w-full rounded-xl bg-slate-900/90 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Alias (optional)</label>
              <input
                type="text"
                placeholder="my-repo"
                value={customName}
                onChange={(e) => setCustomName(e.target.value)}
                className="w-full rounded-xl bg-slate-900/90 border border-slate-700 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-gradient-to-r from-blue-600 to-cyan-500 py-2.5 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            {loading ? 'Importing...' : 'Clone & Analyze'}
          </button>
        </form>

        <form onSubmit={handleZipImport} className="glass-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <FileArchive className="h-4 w-4 text-violet-400" />
            Upload ZIP Repository
          </div>
          <label className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-900/50 p-6 cursor-pointer hover:border-violet-500/60 transition">
            <span className="text-xs font-medium text-slate-200">
              {zipFile ? zipFile.name : 'Select a .zip archive (max 25 MB)'}
            </span>
            <span className="text-[11px] text-slate-500 mt-1">Zip-slip &amp; symlink protections enforced</span>
            <input
              type="file"
              accept=".zip"
              onChange={(e) => setZipFile(e.target.files?.[0] || null)}
              className="hidden"
            />
          </label>
          <button
            type="submit"
            disabled={loading || !zipFile}
            className="w-full rounded-xl bg-gradient-to-r from-violet-600 to-indigo-500 py-2.5 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            {loading ? 'Extracting...' : 'Upload & Analyze'}
          </button>
        </form>

        <div className="glass-card rounded-2xl p-5 flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Sparkles className="h-4 w-4 text-emerald-400" />
              Built-In Benchmark Starter
            </div>
            <p className="text-xs text-slate-400 mt-2 leading-relaxed">
              Load <code className="text-cyan-300">taskflow_engine</code> — a realistic Python task scheduler,
              exponential backoff, and rate limiter codebase with real AST bugs and pytest suites ready for immediate
              offline validation.
            </p>
          </div>
          <button
            onClick={handleSampleImport}
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/15 py-2.5 text-xs font-semibold text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
          >
            <PlayCircle className="h-4 w-4" />
            Import TaskFlow Engine
          </button>
        </div>
      </div>

      <div className="glass-card rounded-2xl p-5">
        <h2 className="text-sm font-semibold text-white mb-4">Imported Repositories ({repos.length})</h2>
        {repos.length === 0 ? (
          <p className="text-xs text-slate-400">No repositories imported yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2.5 pr-4">Repository</th>
                  <th className="py-2.5 pr-4">Source</th>
                  <th className="py-2.5 pr-4">Language</th>
                  <th className="py-2.5 pr-4">Files / Lines</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {repos.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-900/40">
                    <td className="py-3 pr-4 font-medium text-white">{r.name}</td>
                    <td className="py-3 pr-4 uppercase text-slate-400">{r.source_type}</td>
                    <td className="py-3 pr-4 text-cyan-300">{r.primary_language || 'Unknown'}</td>
                    <td className="py-3 pr-4 text-slate-300">
                      {r.total_files} files / {r.total_lines} lines
                    </td>
                    <td className="py-3 pr-4">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="py-3 text-right space-x-2">
                      <button
                        onClick={() => {
                          onSelectRepo(r.id);
                          navigate('/intelligence');
                        }}
                        className="rounded-lg bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-cyan-600/30"
                      >
                        Inspect
                      </button>
                      <button
                        onClick={() => handleDelete(r.id)}
                        className="rounded-lg bg-rose-500/10 p-1.5 text-rose-300 hover:bg-rose-500/20"
                        title="Delete repository"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
