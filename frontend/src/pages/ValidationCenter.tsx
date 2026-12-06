import React, { useEffect, useState } from 'react';
import { CheckCircle2, Play } from 'lucide-react';
import { api } from '../services/api';
import type { BenchmarkTask, ValidationItem } from '../types/studio';
import { SectionHeader, StatusBadge } from '../components/StatusBadges';

export function ValidationCenter({ tasks, onRefresh }: { tasks: BenchmarkTask[]; onRefresh: () => Promise<void> }) {
  const [validations, setValidations] = useState<ValidationItem[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState(tasks[0]?.id || '');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const data = await api.listValidations();
    setValidations(data);
  };

  useEffect(() => {
    load();
  }, []);

  const handleValidate = async () => {
    const targetId = selectedTaskId || tasks[0]?.id;
    if (!targetId) return;
    setBusy(true);
    try {
      await api.validateTask(targetId);
      await load();
      await onRefresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Validation Center"
        subtitle="Isolated sandbox execution reports, pass/fail telemetry, and acceptance criteria verification."
        action={
          tasks.length > 0 && (
            <div className="flex items-center gap-2">
              <select
                value={selectedTaskId || tasks[0]?.id || ''}
                onChange={(e) => setSelectedTaskId(e.target.value)}
                className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white max-w-xs"
              >
                {tasks.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.title}
                  </option>
                ))}
              </select>
              <button
                onClick={handleValidate}
                disabled={busy}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                {busy ? 'Validating...' : 'Run Validation'}
              </button>
            </div>
          )
        }
      />

      {validations.length === 0 ? (
        <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
          No validation reports recorded yet.
        </div>
      ) : (
        <div className="space-y-4">
          {validations.map((v) => (
            <div key={v.id} className="glass-card rounded-2xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  <span className="text-sm font-semibold text-white">{v.task_title}</span>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="font-mono text-slate-400">{v.sandbox_engine}</span>
                  <span className="font-mono text-cyan-300">{v.pass_rate}%</span>
                  <StatusBadge status={v.overall_status} />
                </div>
              </div>
              <p className="text-xs text-slate-300">{v.summary}</p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                {v.criteria_results.map((cr) => (
                  <div key={cr.index} className="rounded-lg bg-slate-900/70 border border-slate-800 p-2.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-slate-200">{cr.criterion}</span>
                      <StatusBadge status={cr.verified ? 'passed' : 'failed'} />
                    </div>
                    <div className="text-[11px] text-slate-400 mt-1">{cr.evidence}</div>
                  </div>
                ))}
              </div>
              {v.stdout && (
                <pre className="rounded-xl bg-slate-950 border border-slate-800 p-3 text-[11px] font-mono text-slate-300 max-h-44 overflow-auto">
                  {v.stdout}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
