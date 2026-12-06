import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  Download,
  FileText,
  FlaskConical,
  Play,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { api, triggerArtifactDownload } from '../services/api';
import type { BenchmarkTask } from '../types/studio';
import { DifficultyBadge, ModeBadge, SectionHeader, StatusBadge } from '../components/StatusBadges';

function DiffViewer({ diffText }: { diffText: string }) {
  if (!diffText.trim()) {
    return (
      <div className="rounded-xl bg-slate-950/90 border border-slate-800 p-3.5 text-xs font-mono text-slate-400">
        No diff recorded (baseline files captured).
      </div>
    );
  }
  return (
    <pre className="rounded-xl bg-slate-950/95 border border-slate-800 p-3.5 text-[11px] font-mono overflow-x-auto max-h-72 leading-relaxed">
      {diffText.split('\n').map((line, i) => {
        let cls = 'text-slate-300';
        if (line.startsWith('+++') || line.startsWith('---')) cls = 'text-slate-400 font-semibold';
        else if (line.startsWith('@@')) cls = 'text-cyan-400';
        else if (line.startsWith('+')) cls = 'text-emerald-300 bg-emerald-500/10 block px-1';
        else if (line.startsWith('-')) cls = 'text-rose-300 bg-rose-500/10 block px-1';
        return (
          <span key={i} className={cls}>
            {line}
            {'\n'}
          </span>
        );
      })}
    </pre>
  );
}

export function TaskDetails({ onRefresh }: { onRefresh: () => Promise<void> }) {
  const { taskId } = useParams<{ taskId: string }>();
  const [task, setTask] = useState<BenchmarkTask | null>(null);
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');

  const load = async () => {
    if (!taskId) return;
    const data = await api.getTask(taskId);
    setTask(data);
  };

  useEffect(() => {
    load();
  }, [taskId]);

  const runAction = async (label: string, fn: () => Promise<unknown>) => {
    setBusy(true);
    setStatusMsg(`Running ${label}...`);
    try {
      await fn();
      await load();
      await onRefresh();
      setStatusMsg(`${label} completed.`);
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : `${label} failed.`);
    } finally {
      setBusy(false);
    }
  };

  const handleExport = async (format: 'json' | 'zip' | 'markdown') => {
    if (!task) return;
    setBusy(true);
    try {
      const exp = await api.exportTask(task.id, format);
      await triggerArtifactDownload(exp.download_url, exp.file_name);
      setStatusMsg(`Exported ${exp.file_name} (${format.toUpperCase()}).`);
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Export failed.');
    } finally {
      setBusy(false);
    }
  };

  if (!task) {
    return <div className="glass-card rounded-2xl p-8 text-sm text-slate-400">Loading task dossier...</div>;
  }

  const stages = [
    { label: '1. Task Spec', done: true },
    { label: '2. Reference Solution', done: Boolean(task.latest_solution) },
    { label: '3. Automated Tests', done: (task.test_cases?.length ?? task.test_count) > 0 },
    { label: '4. Sandbox Validated', done: task.latest_validation?.overall_status === 'passed' },
    { label: '5. Quality Audited', done: Boolean(task.latest_audit) },
  ];

  const nextAction = !task.latest_solution
    ? 'Generate Solution'
    : (task.test_cases?.length ?? task.test_count) === 0
      ? 'Generate Tests'
      : task.latest_validation?.overall_status !== 'passed'
        ? 'Run Sandbox Validation'
        : !task.latest_audit
          ? 'Run Quality Audit'
          : 'Export Benchmark Package';

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 text-xs text-slate-400">
        <Link to="/tasks" className="inline-flex items-center gap-1 hover:text-white">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Task Factory
        </Link>
      </div>

      <SectionHeader
        title={task.title}
        subtitle={`Repository: ${task.repository_name} · Category: ${task.category} · Est. ${task.estimated_minutes} min`}
        action={
          <div className="flex flex-wrap gap-2">
            <ModeBadge mode={task.ai_mode} />
            <DifficultyBadge difficulty={task.difficulty} />
            <StatusBadge status={task.status} />
          </div>
        }
      />

      {/* Lifecycle Stepper */}
      <div className="glass-card rounded-2xl p-4 space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-semibold text-slate-300">Benchmark Readiness Pipeline</span>
          <span className="rounded-full bg-cyan-500/15 border border-cyan-500/30 px-2.5 py-0.5 text-[11px] text-cyan-300">
            Next Step: {nextAction}
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {stages.map((s) => (
            <div
              key={s.label}
              className={`rounded-lg border px-3 py-2 text-xs font-medium ${
                s.done
                  ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
                  : 'border-slate-800 bg-slate-900/70 text-slate-400'
              }`}
            >
              {s.label}
            </div>
          ))}
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {statusMsg}
        </div>
      )}

      <div className="flex flex-wrap gap-2.5">
        <button
          disabled={busy}
          onClick={() => runAction('Solution Engineer', () => api.generateSolution(task.id))}
          className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600/20 border border-blue-500/40 px-3.5 py-2 text-xs font-medium text-blue-200 hover:bg-blue-600/30 disabled:opacity-50"
        >
          <Wrench className="h-3.5 w-3.5" /> Generate Solution
        </button>
        <button
          disabled={busy}
          onClick={() => runAction('Test Engineer', () => api.generateTests(task.id))}
          className="inline-flex items-center gap-1.5 rounded-xl bg-violet-600/20 border border-violet-500/40 px-3.5 py-2 text-xs font-medium text-violet-200 hover:bg-violet-600/30 disabled:opacity-50"
        >
          <FlaskConical className="h-3.5 w-3.5" /> Generate Tests
        </button>
        <button
          disabled={busy}
          onClick={() => runAction('Validation Engineer', () => api.validateTask(task.id))}
          className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600/20 border border-emerald-500/40 px-3.5 py-2 text-xs font-medium text-emerald-200 hover:bg-emerald-600/30 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" /> Run Sandbox Validation
        </button>
        <button
          disabled={busy}
          onClick={() => runAction('Quality Auditor', () => api.auditTask(task.id))}
          className="inline-flex items-center gap-1.5 rounded-xl bg-amber-600/20 border border-amber-500/40 px-3.5 py-2 text-xs font-medium text-amber-200 hover:bg-amber-600/30 disabled:opacity-50"
        >
          <ShieldCheck className="h-3.5 w-3.5" /> Run Quality Audit
        </button>
        <button
          disabled={busy}
          onClick={() => handleExport('zip')}
          className="inline-flex items-center gap-1.5 rounded-xl bg-slate-800 border border-slate-700 px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/40 disabled:opacity-50"
        >
          <Download className="h-3.5 w-3.5 text-cyan-400" /> Export ZIP
        </button>
        <button
          disabled={busy}
          onClick={() => handleExport('json')}
          className="inline-flex items-center gap-1.5 rounded-xl bg-slate-800 border border-slate-700 px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/40 disabled:opacity-50"
        >
          <Download className="h-3.5 w-3.5 text-cyan-400" /> Export JSON
        </button>
        <button
          disabled={busy}
          onClick={() => handleExport('markdown')}
          className="inline-flex items-center gap-1.5 rounded-xl bg-slate-800 border border-slate-700 px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/40 disabled:opacity-50"
        >
          <FileText className="h-3.5 w-3.5 text-emerald-400" /> Export Markdown
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white">Specification</h3>
          <div>
            <div className="text-xs font-semibold text-cyan-400 mb-1">Problem Statement</div>
            <p className="text-xs text-slate-300 leading-relaxed">{task.problem_statement}</p>
          </div>
          <div>
            <div className="text-xs font-semibold text-cyan-400 mb-1">Expected Behavior</div>
            <p className="text-xs text-slate-300 leading-relaxed">{task.expected_behavior}</p>
          </div>
          <div>
            <div className="text-xs font-semibold text-cyan-400 mb-1.5">Target Files</div>
            <div className="flex flex-wrap gap-1.5">
              {task.target_files.map((tf) => (
                <span key={tf} className="rounded bg-slate-900 border border-slate-800 px-2 py-0.5 font-mono text-[11px] text-cyan-300">
                  {tf}
                </span>
              ))}
            </div>
          </div>
          <div>
            <div className="text-xs font-semibold text-cyan-400 mb-1.5">Acceptance Criteria</div>
            <ul className="space-y-1.5">
              {task.acceptance_criteria.map((c, idx) => (
                <li key={idx} className="flex items-start gap-2 text-xs text-slate-200">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                  <span>{c}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Reference Solution &amp; Diff</h3>
            {task.latest_solution && <ModeBadge mode={task.latest_solution.ai_mode} />}
          </div>
          {task.latest_solution ? (
            <>
              <p className="text-xs text-slate-300">{task.latest_solution.summary}</p>
              {task.latest_solution.implementation_notes && (
                <p className="text-[11px] text-slate-400 italic">{task.latest_solution.implementation_notes}</p>
              )}
              <DiffViewer diffText={task.latest_solution.diff_text} />
            </>
          ) : (
            <p className="text-xs text-slate-400">No reference solution generated yet.</p>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white">Validation Report</h3>
          {task.latest_validation ? (
            <>
              <div className="flex items-center justify-between text-xs">
                <StatusBadge status={task.latest_validation.overall_status} />
                <span className="font-mono text-cyan-300">Pass Rate: {task.latest_validation.pass_rate}%</span>
              </div>
              <p className="text-xs text-slate-300">{task.latest_validation.summary}</p>
              {task.latest_validation.criteria_results?.length > 0 && (
                <div className="space-y-1.5">
                  {task.latest_validation.criteria_results.map((cr) => (
                    <div key={cr.index} className="rounded-lg bg-slate-900/70 border border-slate-800 px-2.5 py-1.5 text-[11px] flex items-center justify-between gap-2">
                      <span className="text-slate-300 truncate">{cr.criterion}</span>
                      <StatusBadge status={cr.verified ? 'passed' : 'failed'} />
                    </div>
                  ))}
                </div>
              )}
              {task.executions?.[0] && (
                <pre className="rounded-xl bg-slate-950/90 border border-slate-800 p-3 text-[11px] font-mono text-slate-300 overflow-x-auto max-h-56">
                  {task.executions[0].stdout || task.executions[0].stderr}
                </pre>
              )}
            </>
          ) : (
            <p className="text-xs text-slate-400">Not validated yet.</p>
          )}
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Quality Audit</h3>
            {task.latest_audit && <ModeBadge mode={task.latest_audit.ai_mode} />}
          </div>
          {task.latest_audit ? (
            <>
              <div className="flex items-center justify-between">
                <span className="text-2xl font-bold text-white">{task.latest_audit.overall_score}/100</span>
                <StatusBadge status={task.latest_audit.verdict} />
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
                <div className="rounded-lg bg-slate-900/70 p-2">Realism: {task.latest_audit.realism_score}</div>
                <div className="rounded-lg bg-slate-900/70 p-2">Clarity: {task.latest_audit.clarity_score}</div>
                <div className="rounded-lg bg-slate-900/70 p-2">Calibration: {task.latest_audit.difficulty_calibration_score}</div>
                <div className="rounded-lg bg-slate-900/70 p-2">Non-Ambiguity: {task.latest_audit.ambiguity_score}</div>
                <div className="rounded-lg bg-slate-900/70 p-2">Reproducibility: {task.latest_audit.reproducibility_score}</div>
              </div>
              <p className="text-xs text-slate-300">{task.latest_audit.summary}</p>
              {task.latest_audit.recommendations?.length > 0 && (
                <ul className="space-y-1 text-[11px] text-amber-200/90 list-disc pl-4">
                  {task.latest_audit.recommendations.map((rec, i) => (
                    <li key={i}>{rec}</li>
                  ))}
                </ul>
              )}
            </>
          ) : (
            <p className="text-xs text-slate-400">Not audited yet.</p>
          )}
        </div>
      </div>
    </div>
  );
}
