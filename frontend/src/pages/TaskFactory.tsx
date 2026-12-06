import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Filter, Plus, Sparkles } from 'lucide-react';
import { api } from '../services/api';
import type { BenchmarkTask, Repository } from '../types/studio';
import { DifficultyBadge, ModeBadge, SectionHeader, StatusBadge } from '../components/StatusBadges';

interface Props {
  selectedRepo: Repository | undefined;
  tasks: BenchmarkTask[];
  onRefresh: () => Promise<void>;
}

export function TaskFactory({ selectedRepo, tasks, onRefresh }: Props) {
  const [difficulty, setDifficulty] = useState('all');
  const [search, setSearch] = useState('');
  const [count, setCount] = useState(3);
  const [busy, setBusy] = useState(false);

  const filtered = tasks.filter((t) => {
    if (difficulty !== 'all' && t.difficulty !== difficulty) return false;
    if (search.trim() && !t.title.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  const handleGenerate = async () => {
    if (!selectedRepo) return;
    setBusy(true);
    try {
      await api.generateTasks(selectedRepo.id, count);
      await onRefresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Task Factory"
        subtitle="Synthesize, filter, and inspect coding benchmark tasks derived from imported repositories."
        action={
          <div className="flex items-center gap-2">
            <select
              value={count}
              onChange={(e) => setCount(Number(e.target.value))}
              className="rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white"
            >
              <option value={1}>1 Task</option>
              <option value={3}>3 Tasks</option>
              <option value={5}>5 Tasks</option>
            </select>
            <button
              onClick={handleGenerate}
              disabled={busy || !selectedRepo}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-500 px-4 py-2 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              {busy ? 'Generating...' : 'Generate Tasks'}
            </button>
          </div>
        }
      />

      <div className="glass-card rounded-2xl p-4 flex flex-wrap items-center gap-3">
        <Filter className="h-4 w-4 text-slate-400" />
        <input
          type="text"
          placeholder="Filter tasks by title..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="flex-1 min-w-[200px] rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs text-white focus:outline-none focus:border-cyan-500"
        />
        <div className="flex items-center gap-1.5">
          {['all', 'easy', 'medium', 'hard'].map((d) => (
            <button
              key={d}
              onClick={() => setDifficulty(d)}
              className={`rounded-lg px-3 py-1.5 text-xs capitalize transition ${
                difficulty === d
                  ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
                  : 'bg-slate-900 text-slate-400 border border-slate-800 hover:text-white'
              }`}
            >
              {d}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center text-sm text-slate-400">
          No tasks match your filter. Click &ldquo;Generate Tasks&rdquo; to create tasks for the active repository.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.map((task) => (
            <Link
              key={task.id}
              to={`/tasks/${task.id}`}
              className="glass-card rounded-2xl p-5 hover:border-cyan-500/40 transition flex flex-col justify-between space-y-4"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-sm font-semibold text-white leading-snug">{task.title}</h3>
                  <ModeBadge mode={task.ai_mode} />
                </div>
                <p className="mt-2 text-xs text-slate-400 line-clamp-2">{task.problem_statement}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {task.target_files.map((f) => (
                    <span key={f} className="rounded bg-slate-900 px-2 py-0.5 font-mono text-[11px] text-cyan-300">
                      {f}
                    </span>
                  ))}
                </div>
              </div>

              <div className="pt-3 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <DifficultyBadge difficulty={task.difficulty} />
                  <StatusBadge status={task.status} />
                </div>
                <div className="flex items-center gap-3 text-slate-400">
                  <span>{task.test_count} tests</span>
                  <span className="inline-flex items-center gap-1 text-amber-300">
                    <Sparkles className="h-3 w-3" /> {task.quality_score ?? '—'}
                  </span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
