import React, { useEffect, useState } from 'react';
import { RefreshCw, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { AuditItem, BenchmarkTask } from '../types/studio';
import { ModeBadge, SectionHeader, StatusBadge } from '../components/StatusBadges';

export function QualityAuditor({ tasks, onRefresh }: { tasks: BenchmarkTask[]; onRefresh: () => Promise<void> }) {
  const [audits, setAudits] = useState<AuditItem[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState(tasks[0]?.id || '');
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setAudits(await api.listAudits());
  };

  useEffect(() => {
    load();
  }, []);

  const handleAudit = async () => {
    const id = selectedTaskId || tasks[0]?.id;
    if (!id) return;
    setBusy(true);
    try {
      await api.auditTask(id);
      await load();
      await onRefresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Quality Auditor"
        subtitle="Measurable benchmark task scoring across realism, clarity, calibration, ambiguity, and reproducibility."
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
                onClick={handleAudit}
                disabled={busy}
                className="inline-flex items-center gap-2 rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-500 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
                Audit Task
              </button>
            </div>
          )
        }
      />

      {audits.length === 0 ? (
        <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
          No quality audits computed yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {audits.map((a) => (
            <div key={a.id} className="glass-card rounded-2xl p-5 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-amber-400" />
                    <h3 className="text-sm font-semibold text-white">{a.task_title}</h3>
                  </div>
                  <p className="text-xs text-slate-400 mt-1">{a.summary}</p>
                </div>
                <div className="text-right shrink-0 space-y-1">
                  <div className="text-2xl font-bold text-white">{a.overall_score}</div>
                  <StatusBadge status={a.verdict} />
                </div>
              </div>

              <div className="space-y-2 text-xs">
                {[
                  ['Realism', a.realism_score],
                  ['Clarity', a.clarity_score],
                  ['Difficulty Calibration', a.difficulty_calibration_score],
                  ['Non-Ambiguity', a.ambiguity_score],
                  ['Reproducibility', a.reproducibility_score],
                ].map(([label, score]) => (
                  <div key={String(label)}>
                    <div className="flex justify-between text-slate-300 mb-1">
                      <span>{label}</span>
                      <span className="font-mono">{score}/100</span>
                    </div>
                    <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-400"
                        style={{ width: `${Math.min(100, Number(score))}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-slate-800/80 text-xs">
                <ModeBadge mode={a.ai_mode} />
                <span className="text-slate-400">{a.recommendations[0]}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
