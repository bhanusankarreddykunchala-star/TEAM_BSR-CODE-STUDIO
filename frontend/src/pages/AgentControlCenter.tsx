import React, { useState } from 'react';
import { Bot, CheckCircle2, Play, ShieldCheck, Wrench, FlaskConical, FolderSearch, FileText } from 'lucide-react';
import { api } from '../services/api';
import type { AgentHistoryItem, BenchmarkTask, Repository } from '../types/studio';
import { ModeBadge, SectionHeader, StatusBadge } from '../components/StatusBadges';

interface Props {
  selectedRepo: Repository | undefined;
  tasks: BenchmarkTask[];
  history: AgentHistoryItem[];
  onRefresh: () => Promise<void>;
}

const AGENTS = [
  {
    name: 'Repository Analyst',
    role: 'Agent 1 · AST & Architecture',
    desc: 'Scans repo tree, languages, frameworks, AST symbols, and detects engineering opportunities.',
    icon: FolderSearch,
  },
  {
    name: 'Task Architect',
    role: 'Agent 2 · Benchmark Designer',
    desc: 'Converts discovered opportunities into structured problem statements and acceptance criteria.',
    icon: FileText,
  },
  {
    name: 'Solution Engineer',
    role: 'Agent 3 · Reference Patch',
    desc: 'Generates reference source modifications, unified diffs, and implementation rationale.',
    icon: Wrench,
  },
  {
    name: 'Test Engineer',
    role: 'Agent 4 · Automated Suites',
    desc: 'Synthesizes unit, edge-case, and regression pytest files targeting acceptance criteria.',
    icon: FlaskConical,
  },
  {
    name: 'Validation Engineer',
    role: 'Agent 5 · Sandbox Verifier',
    desc: 'Runs pytest in an isolated sandbox and builds pass/fail validation reports.',
    icon: CheckCircle2,
  },
  {
    name: 'Quality Auditor',
    role: 'Agent 6 · Benchmark Grader',
    desc: 'Scores realism, clarity, ambiguity, calibration, and reproducibility on a 100-pt rubric.',
    icon: ShieldCheck,
  },
];

export function AgentControlCenter({ selectedRepo, tasks, history, onRefresh }: Props) {
  const [taskCount, setTaskCount] = useState(3);
  const [selectedTaskId, setSelectedTaskId] = useState('');
  const [running, setRunning] = useState(false);
  const [log, setLog] = useState('');

  const activeTaskId = selectedTaskId || tasks[0]?.id || '';

  const runFull = async () => {
    if (!selectedRepo) return;
    setRunning(true);
    setLog(`Executing full 6-agent pipeline for ${selectedRepo.name}...`);
    try {
      const res = await api.runPipeline(selectedRepo.id, taskCount, true);
      await onRefresh();
      setLog(`Pipeline ${res.pipeline_run_id.slice(0, 8)} finished: ${res.tasks.length} tasks validated & exported.`);
    } catch (err) {
      setLog(err instanceof Error ? err.message : 'Pipeline failed.');
    } finally {
      setRunning(false);
    }
  };

  const runStage = async (agentName: string) => {
    setRunning(true);
    setLog(`Running ${agentName}...`);
    try {
      if (agentName === 'Repository Analyst' && selectedRepo) {
        await api.analyzeRepository(selectedRepo.id);
      } else if (agentName === 'Task Architect' && selectedRepo) {
        await api.generateTasks(selectedRepo.id, taskCount);
      } else if (agentName === 'Solution Engineer' && activeTaskId) {
        await api.generateSolution(activeTaskId);
      } else if (agentName === 'Test Engineer' && activeTaskId) {
        await api.generateTests(activeTaskId);
      } else if (agentName === 'Validation Engineer' && activeTaskId) {
        await api.validateTask(activeTaskId);
      } else if (agentName === 'Quality Auditor' && activeTaskId) {
        await api.auditTask(activeTaskId);
      } else {
        throw new Error('Select a repository or task first.');
      }
      await onRefresh();
      setLog(`${agentName} completed successfully.`);
    } catch (err) {
      setLog(err instanceof Error ? err.message : 'Agent execution error.');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="AI Agent Control Center"
        subtitle="Coordinate the 6 specialized agents individually or execute the end-to-end 13-step Benchmark Factory."
        action={
          <div className="flex items-center gap-2">
            <select
              value={taskCount}
              onChange={(e) => setTaskCount(Number(e.target.value))}
              className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            >
              <option value={1}>1 Task</option>
              <option value={2}>2 Tasks</option>
              <option value={3}>3 Tasks</option>
              <option value={5}>5 Tasks</option>
            </select>
            <button
              onClick={runFull}
              disabled={running || !selectedRepo}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {running ? 'Running Pipeline...' : 'Run Full 13-Step Pipeline'}
            </button>
          </div>
        }
      />

      {log && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-xs text-cyan-200">
          {log}
        </div>
      )}

      {tasks.length > 0 && (
        <div className="glass-card rounded-2xl p-4 flex flex-wrap items-center gap-3">
          <span className="text-xs text-slate-400">Target Task for Single-Agent Runs:</span>
          <select
            value={activeTaskId}
            onChange={(e) => setSelectedTaskId(e.target.value)}
            className="flex-1 min-w-[240px] rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs text-white"
          >
            {tasks.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title} ({t.status})
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {AGENTS.map((ag) => {
          const Icon = ag.icon;
          const lastRun = history.find((h) => h.agent_name === ag.name);
          return (
            <div key={ag.name} className="glass-card rounded-2xl p-5 flex flex-col justify-between space-y-4">
              <div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-xl bg-blue-500/15 border border-blue-500/30 text-cyan-300">
                      <Icon className="h-4 w-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-semibold text-white">{ag.name}</h3>
                      <div className="text-[11px] text-slate-400">{ag.role}</div>
                    </div>
                  </div>
                  {lastRun && <ModeBadge mode={lastRun.ai_mode} />}
                </div>
                <p className="mt-3 text-xs text-slate-300 leading-relaxed">{ag.desc}</p>
              </div>

              <div className="pt-2 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] text-slate-500">
                  {lastRun ? `Last: ${lastRun.duration_ms} ms` : 'Not run yet'}
                </span>
                <button
                  onClick={() => runStage(ag.name)}
                  disabled={running}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-cyan-300 hover:bg-cyan-500/20 disabled:opacity-50"
                >
                  <Bot className="h-3.5 w-3.5" /> Run Agent
                </button>
              </div>
            </div>
          );
        })}
      </div>

      <div className="glass-card rounded-2xl p-5">
        <h3 className="text-sm font-semibold text-white mb-3">Recent Agent Executions</h3>
        <div className="space-y-2 max-h-72 overflow-y-auto">
          {history.slice(0, 12).map((h) => (
            <div
              key={h.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-900/70 border border-slate-800 px-3.5 py-2.5 text-xs"
            >
              <div className="flex items-center gap-3">
                <span className="font-semibold text-white">{h.agent_name}</span>
                <span className="font-mono text-slate-400">{h.stage}</span>
              </div>
              <div className="flex items-center gap-2.5">
                <span className="font-mono text-slate-400">{h.model_used}</span>
                <span className="text-slate-400">{h.duration_ms} ms</span>
                <StatusBadge status={h.status} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
