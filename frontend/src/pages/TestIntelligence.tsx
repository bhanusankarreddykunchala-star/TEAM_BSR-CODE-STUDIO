import React, { useEffect, useState } from 'react';
import { FlaskConical, RefreshCw } from 'lucide-react';
import { api } from '../services/api';
import type { BenchmarkTask, TestCaseItem } from '../types/studio';
import { ModeBadge, SectionHeader } from '../components/StatusBadges';

export function TestIntelligence({ tasks, onRefresh }: { tasks: BenchmarkTask[]; onRefresh: () => Promise<void> }) {
  const [selectedTaskId, setSelectedTaskId] = useState(tasks[0]?.id || '');
  const [testCases, setTestCases] = useState<TestCaseItem[]>([]);
  const [busy, setBusy] = useState(false);

  const activeId = selectedTaskId || tasks[0]?.id || '';

  useEffect(() => {
    if (!activeId) return;
    api.getTask(activeId).then((t) => setTestCases(t.test_cases || []));
  }, [activeId]);

  const handleRegenerate = async () => {
    if (!activeId) return;
    setBusy(true);
    try {
      const cases = await api.generateTests(activeId);
      setTestCases(cases);
      await onRefresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Test Intelligence"
        subtitle="Inspect automated unit, edge-case, and regression pytest suites generated for benchmark tasks."
        action={
          <button
            onClick={handleRegenerate}
            disabled={busy || !activeId}
            className="inline-flex items-center gap-2 rounded-xl bg-violet-600 px-4 py-2 text-xs font-semibold text-white hover:bg-violet-500 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
            Regenerate Tests
          </button>
        }
      />

      {tasks.length > 0 && (
        <div className="glass-card rounded-2xl p-4">
          <label className="block text-xs text-slate-400 mb-1.5">Select Benchmark Task</label>
          <select
            value={activeId}
            onChange={(e) => setSelectedTaskId(e.target.value)}
            className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
          >
            {tasks.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title} ({t.test_count} test suites)
              </option>
            ))}
          </select>
        </div>
      )}

      {testCases.length === 0 ? (
        <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
          No generated test cases yet for this task.
        </div>
      ) : (
        <div className="space-y-4">
          {testCases.map((tc) => (
            <div key={tc.id} className="glass-card rounded-2xl p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <FlaskConical className="h-4 w-4 text-cyan-400" />
                  <span className="text-sm font-semibold text-white">{tc.name}</span>
                  <span className="rounded bg-blue-500/15 px-2 py-0.5 text-[11px] uppercase text-blue-300">
                    {tc.test_type}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-slate-400">{tc.file_path}</span>
                  <ModeBadge mode={tc.ai_mode} />
                </div>
              </div>
              <p className="text-xs text-slate-400">{tc.description}</p>
              <pre className="rounded-xl bg-slate-950 border border-slate-800 p-4 text-xs font-mono text-cyan-200 overflow-x-auto">
                {tc.code}
              </pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
