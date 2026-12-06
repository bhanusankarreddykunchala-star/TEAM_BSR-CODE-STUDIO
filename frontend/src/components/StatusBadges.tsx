import React from 'react';

export function ModeBadge({ mode }: { mode?: string }) {
  const isGemini = mode === 'gemini';
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold tracking-wide uppercase border ${
        isGemini
          ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
          : 'bg-amber-500/10 text-amber-300 border-amber-500/30'
      }`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${isGemini ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}`} />
      {isGemini ? 'Gemini Live' : 'Demo Mode'}
    </span>
  );
}

export function DifficultyBadge({ difficulty }: { difficulty: string }) {
  const styles: Record<string, string> = {
    easy: 'bg-cyan-500/10 text-cyan-300 border-cyan-500/30',
    medium: 'bg-violet-500/10 text-violet-300 border-violet-500/30',
    hard: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
  };
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium border capitalize ${
        styles[difficulty] || styles.medium
      }`}
    >
      {difficulty}
    </span>
  );
}

export function StatusBadge({ status }: { status?: string | null }) {
  const val = (status || 'pending').toLowerCase();
  const isGood = ['passed', 'validated', 'benchmark_ready', 'approved', 'completed', 'analyzed'].includes(val);
  const isBad = ['failed', 'validation_failed', 'rejected', 'error', 'timeout'].includes(val);
  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium border capitalize ${
        isGood
          ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
          : isBad
            ? 'bg-rose-500/10 text-rose-300 border-rose-500/30'
            : 'bg-blue-500/10 text-blue-300 border-blue-500/30'
      }`}
    >
      {val.replace(/_/g, ' ')}
    </span>
  );
}

export function SectionHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between mb-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white">{title}</h1>
        <p className="text-sm text-slate-400 mt-1">{subtitle}</p>
      </div>
      {action && <div className="flex items-center gap-2.5">{action}</div>}
    </div>
  );
}
