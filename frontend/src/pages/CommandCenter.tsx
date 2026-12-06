import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Cpu,
  Database,
  FolderGit2,
  Play,
  Rocket,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { api } from '../services/api';
import type { AnalyticsOverview, BenchmarkTask, Repository, SystemHealth } from '../types/studio';
import { DifficultyBadge, ModeBadge, SectionHeader, StatusBadge } from '../components/StatusBadges';

interface Props {
  health: SystemHealth | null;
  repos: Repository[];
  selectedRepo: Repository | undefined;
  tasks: BenchmarkTask[];
  analytics: AnalyticsOverview | null;
  onRefresh: () => Promise<void>;
  onSelectRepo: (id: string) => void;
}

export function CommandCenter({
  health,
  repos,
  selectedRepo,
  tasks,
  analytics,
  onRefresh,
  onSelectRepo,
}: Props) {
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');

  const handleQuickStartSample = async () => {
    setBusy(true);
    setStatusMsg('Importing TaskFlow Engine sample repository and running 13-step factory pipeline...');
    try {
      const imported = await api.importSample('taskflow_engine');
      onSelectRepo(imported.repository.id);
      await api.runPipeline(imported.repository.id, 3, true);
      await onRefresh();
      setStatusMsg('Sample repository imported, analyzed, solved, test-validated, audited, and exported!');
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Quick start failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleRunActivePipeline = async () => {
    if (!selectedRepo) return;
    setBusy(true);
    setStatusMsg(`Running 6-agent pipeline for ${selectedRepo.name}...`);
    try {
      await api.runPipeline(selectedRepo.id, 3, true);
      await onRefresh();
      setStatusMsg(`Completed benchmark pipeline for ${selectedRepo.name}.`);
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Pipeline failed.');
    } finally {
      setBusy(false);
    }
  };

  const kpis = [
    {
      label: 'Repositories Imported',
      value: analytics?.counts.repositories ?? repos.length,
      icon: FolderGit2,
      accent: 'from-blue-500/20 to-cyan-500/10 border-blue-500/30 text-cyan-300',
    },
    {
      label: 'Benchmark Tasks',
      value: analytics?.counts.tasks ?? tasks.length,
      icon: Cpu,
      accent: 'from-violet-500/20 to-fuchsia-500/10 border-violet-500/30 text-violet-300',
    },
    {
      label: 'Sandbox Pass Rate',
      value: `${analytics?.averages.validation_pass_rate ?? 0}%`,
      icon: CheckCircle2,
      accent: 'from-emerald-500/20 to-teal-500/10 border-emerald-500/30 text-emerald-300',
    },
    {
      label: 'Avg Quality Score',
      value: `${analytics?.averages.quality_score ?? 0}/100`,
      icon: ShieldCheck,
      accent: 'from-amber-500/20 to-orange-500/10 border-amber-500/30 text-amber-300',
    },
  ];

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Command Center"
        subtitle="AI-powered Coding Task Factory transforming software repositories into validated benchmark suites."
        action={
          <>
            <button
              onClick={handleQuickStartSample}
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-500 px-4 py-2.5 text-xs font-semibold text-white shadow-lg shadow-blue-500/25 hover:brightness-110 disabled:opacity-50 transition"
            >
              <Rocket className="h-4 w-4" />
              {busy ? 'Running...' : 'Quick-Start Demo Repo'}
            </button>
            {selectedRepo && (
              <button
                onClick={handleRunActivePipeline}
                disabled={busy}
                className="inline-flex items-center gap-2 rounded-xl border border-violet-500/40 bg-violet-500/15 px-4 py-2.5 text-xs font-semibold text-violet-200 hover:bg-violet-500/25 disabled:opacity-50 transition"
              >
                <Play className="h-4 w-4" />
                Run Full Pipeline
              </button>
            )}
          </>
        }
      />

      {statusMsg && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-xs text-cyan-200 flex items-center justify-between">
          <span>{statusMsg}</span>
          <button onClick={() => setStatusMsg('')} className="text-cyan-400 hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((kpi, idx) => {
          const Icon = kpi.icon;
          return (
            <motion.div
              key={kpi.label}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.05 }}
              className={`rounded-2xl bg-gradient-to-br ${kpi.accent} border p-5 backdrop-blur-md`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-300">{kpi.label}</span>
                <Icon className="h-4 w-4 opacity-90" />
              </div>
              <div className="mt-3 text-3xl font-bold text-white tracking-tight">{kpi.value}</div>
            </motion.div>
          );
        })}
      </div>

      <div className="glass-card rounded-2xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <span className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
            10-Step Coding Task Factory Workflow
          </span>
          <span className="text-[11px] text-slate-400">
            {repos.length === 0
              ? 'Next: Import a repository'
              : tasks.length === 0
                ? 'Next: Generate benchmark tasks'
                : 'Pipeline active — inspect tasks or export benchmarks'}
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-5 lg:grid-cols-10 gap-2 text-[11px]">
          {[
            { step: '1. Import', to: '/import', done: repos.length > 0 },
            { step: '2. Analyze', to: '/intelligence', done: repos.some((r) => r.status === 'analyzed') },
            { step: '3. Opportunities', to: '/intelligence', done: repos.some((r) => r.status === 'analyzed') },
            { step: '4. Task Spec', to: '/tasks', done: tasks.length > 0 },
            { step: '5. Solution', to: '/tasks', done: tasks.some((t) => t.has_solution) },
            { step: '6. Tests', to: '/tests', done: tasks.some((t) => t.test_count > 0) },
            { step: '7. Sandbox', to: '/workspace', done: (analytics?.counts.validations ?? 0) > 0 },
            { step: '8. Validate', to: '/validation', done: tasks.some((t) => t.validation_status === 'passed') },
            { step: '9. Audit', to: '/auditor', done: tasks.some((t) => t.audit_verdict === 'approved') },
            { step: '10. Export', to: '/benchmark', done: (analytics?.counts.exports ?? 0) > 0 },
          ].map((item) => (
            <Link
              key={item.step}
              to={item.to}
              className={`rounded-lg border px-2.5 py-2 text-center font-medium transition ${
                item.done
                  ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200 hover:bg-emerald-500/20'
                  : 'border-slate-800 bg-slate-900/70 text-slate-400 hover:border-cyan-500/40 hover:text-white'
              }`}
            >
              {item.step}
            </Link>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 glass-card rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-cyan-400" />
              Recent Benchmark Tasks
            </h2>
            <Link to="/tasks" className="text-xs text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1">
              View All <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {tasks.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-700 p-8 text-center">
              <p className="text-sm text-slate-400">No benchmark tasks generated yet.</p>
              <p className="text-xs text-slate-500 mt-1">
                Click &ldquo;Quick-Start Demo Repo&rdquo; above or visit Repository Import to get started.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {tasks.slice(0, 5).map((task) => (
                <Link
                  key={task.id}
                  to={`/tasks/${task.id}`}
                  className="block rounded-xl border border-slate-800/90 bg-slate-900/60 p-3.5 hover:border-cyan-500/40 transition"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-medium text-white">{task.title}</span>
                    <div className="flex items-center gap-2">
                      <DifficultyBadge difficulty={task.difficulty} />
                      <StatusBadge status={task.status} />
                    </div>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-slate-400">
                    <span>Repo: {task.repository_name}</span>
                    <span>Tests: {task.test_count}</span>
                    <span>Pass Rate: {task.validation_pass_rate ?? 0}%</span>
                    <span>Quality: {task.quality_score ?? 'N/A'}/100</span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="glass-card rounded-2xl p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Bot className="h-4 w-4 text-violet-400" />
            Platform Telemetry
          </h2>
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg bg-slate-900/70 p-3 border border-slate-800">
              <span className="text-slate-400">AI Generation Mode</span>
              <ModeBadge mode={health?.ai_mode} />
            </div>
            <div className="flex items-center justify-between rounded-lg bg-slate-900/70 p-3 border border-slate-800">
              <span className="text-slate-400">Configured Model</span>
              <span className="font-mono text-slate-200">{health?.gemini_model || 'gemini-2.5-flash'}</span>
            </div>
            <div className="flex items-center justify-between rounded-lg bg-slate-900/70 p-3 border border-slate-800">
              <span className="text-slate-400 flex items-center gap-1.5">
                <Database className="h-3.5 w-3.5 text-cyan-400" /> Persistence
              </span>
              <span className="uppercase font-mono text-slate-200">{health?.database_dialect || 'sqlite'}</span>
            </div>
            <div className="flex items-center justify-between rounded-lg bg-slate-900/70 p-3 border border-slate-800">
              <span className="text-slate-400">Agent Runs Logged</span>
              <span className="font-mono text-cyan-300">{analytics?.counts.agent_executions ?? 0}</span>
            </div>
          </div>

          <div className="pt-2 grid grid-cols-2 gap-2">
            <Link
              to="/import"
              className="flex items-center justify-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900/80 py-2.5 text-xs font-medium text-slate-200 hover:border-cyan-500/40"
            >
              <UploadCloud className="h-3.5 w-3.5 text-cyan-400" /> Import Repo
            </Link>
            <Link
              to="/settings"
              className="flex items-center justify-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900/80 py-2.5 text-xs font-medium text-slate-200 hover:border-violet-500/40"
            >
              Configure AI
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
