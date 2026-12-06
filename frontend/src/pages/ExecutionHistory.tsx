import React from 'react';
import { History } from 'lucide-react';
import type { AgentHistoryItem } from '../types/studio';
import { ModeBadge, SectionHeader, StatusBadge } from '../components/StatusBadges';

export function ExecutionHistory({ history }: { history: AgentHistoryItem[] }) {
  return (
    <div className="space-y-6">
      <SectionHeader
        title="Execution History"
        subtitle="Chronological audit trail of every AI agent invocation, sandbox execution, and structured I/O payload."
      />

      <div className="glass-card rounded-2xl p-5">
        {history.length === 0 ? (
          <p className="text-xs text-slate-400">No execution events logged yet.</p>
        ) : (
          <div className="space-y-3">
            {history.map((item) => (
              <details key={item.id} className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5 text-xs">
                <summary className="cursor-pointer flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <History className="h-3.5 w-3.5 text-cyan-400" />
                    <span className="font-semibold text-white">{item.agent_name}</span>
                    <span className="font-mono text-slate-400">{item.stage}</span>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <ModeBadge mode={item.ai_mode} />
                    <span className="font-mono text-slate-400">{item.duration_ms} ms</span>
                    <StatusBadge status={item.status} />
                  </div>
                </summary>
                <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3 pt-3 border-t border-slate-800/80">
                  <div>
                    <div className="text-[11px] font-semibold text-slate-400 mb-1">Structured Input</div>
                    <pre className="rounded-lg bg-slate-950 p-2.5 text-[11px] font-mono text-slate-300 overflow-x-auto">
                      {JSON.stringify(item.input_payload, null, 2)}
                    </pre>
                  </div>
                  <div>
                    <div className="text-[11px] font-semibold text-slate-400 mb-1">Structured Output</div>
                    <pre className="rounded-lg bg-slate-950 p-2.5 text-[11px] font-mono text-cyan-200 overflow-x-auto">
                      {JSON.stringify(item.output_payload, null, 2)}
                    </pre>
                  </div>
                </div>
              </details>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
