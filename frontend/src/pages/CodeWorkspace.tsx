import React, { useEffect, useState } from 'react';
import Editor from '@monaco-editor/react';
import { Play, Save, Terminal } from 'lucide-react';
import { api } from '../services/api';
import type { Repository, RepositoryFile } from '../types/studio';
import { SectionHeader } from '../components/StatusBadges';

export function CodeWorkspace({ selectedRepo }: { selectedRepo: Repository | undefined }) {
  const [files, setFiles] = useState<RepositoryFile[]>([]);
  const [activePath, setActivePath] = useState('');
  const [code, setCode] = useState('');
  const [testOutput, setTestOutput] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!selectedRepo) return;
    api.listFiles(selectedRepo.id).then((list) => {
      setFiles(list);
      const first = list.find((f) => f.extension === '.py') || list[0];
      if (first) openFile(first.relative_path);
    });
  }, [selectedRepo?.id]);

  const openFile = async (rel: string) => {
    if (!selectedRepo) return;
    setActivePath(rel);
    const data = await api.readFile(selectedRepo.id, rel);
    setCode(data.content);
  };

  const handleSave = async () => {
    if (!selectedRepo || !activePath) return;
    setBusy(true);
    try {
      await api.saveFile(selectedRepo.id, activePath, code);
      setTestOutput(`Saved ${activePath} to workspace.`);
    } finally {
      setBusy(false);
    }
  };

  const handleRunTests = async () => {
    if (!selectedRepo) return;
    setBusy(true);
    setTestOutput('Running isolated pytest suite...');
    try {
      const overrides = activePath ? [{ path: activePath, content: code }] : [];
      const res = await api.runRepoTests(selectedRepo.id, overrides);
      setTestOutput(
        `[${res.sandbox_engine}] Status: ${res.status.toUpperCase()} | ${res.passed_tests}/${res.total_tests} passed (${res.duration_ms} ms)\n\n${res.stdout}\n${res.stderr}`
      );
    } catch (err) {
      setTestOutput(err instanceof Error ? err.message : 'Test run failed.');
    } finally {
      setBusy(false);
    }
  };

  const detectLang = (path: string) => {
    if (path.endsWith('.py')) return 'python';
    if (path.endsWith('.ts') || path.endsWith('.tsx')) return 'typescript';
    if (path.endsWith('.js') || path.endsWith('.jsx')) return 'javascript';
    if (path.endsWith('.json')) return 'json';
    if (path.endsWith('.md')) return 'markdown';
    return 'plaintext';
  };

  if (!selectedRepo) {
    return (
      <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
        Select or import a repository to open the Code Workspace.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <SectionHeader
        title="Code Workspace"
        subtitle={`Inspect, edit, and sandbox-test files in ${selectedRepo.name} using Monaco Editor.`}
        action={
          <>
            <button
              onClick={handleSave}
              disabled={busy || !activePath}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/40 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5 text-cyan-400" /> Save File
            </button>
            <button
              onClick={handleRunTests}
              disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" /> Run Sandbox Pytest
            </button>
          </>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <div className="glass-card rounded-2xl p-3 max-h-[540px] overflow-y-auto">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 px-2 mb-2">
            Workspace Files
          </div>
          <div className="space-y-1">
            {files.map((f) => (
              <button
                key={f.id}
                onClick={() => openFile(f.relative_path)}
                className={`w-full text-left rounded-lg px-2.5 py-1.5 text-xs font-mono truncate transition ${
                  activePath === f.relative_path
                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30'
                    : 'text-slate-300 hover:bg-slate-800/60'
                }`}
              >
                {f.relative_path}
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-3 space-y-4">
          <div className="glass-card rounded-2xl overflow-hidden border border-slate-800">
            <div className="bg-slate-900/90 px-4 py-2 text-xs font-mono text-slate-300 border-b border-slate-800">
              {activePath || 'Select a file'}
            </div>
            <Editor
              height="360px"
              theme="vs-dark"
              language={detectLang(activePath)}
              value={code}
              onChange={(val) => setCode(val ?? '')}
              options={{ minimap: { enabled: false }, fontSize: 13, scrollBeyondLastLine: false }}
            />
          </div>

          <div className="glass-card rounded-2xl p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-300 mb-2">
              <Terminal className="h-3.5 w-3.5 text-emerald-400" /> Sandbox Execution Console
            </div>
            <pre className="rounded-xl bg-slate-950 border border-slate-800 p-3 text-[11px] font-mono text-slate-300 max-h-48 overflow-auto whitespace-pre-wrap">
              {testOutput || 'Click "Run Sandbox Pytest" to execute tests against the active buffer in an isolated sandbox.'}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
}
