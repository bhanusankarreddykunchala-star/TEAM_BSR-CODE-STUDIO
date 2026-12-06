import React, { useEffect, useState } from 'react';
import { AlertTriangle, Code, Folder, FileCode, RefreshCw } from 'lucide-react';
import { api } from '../services/api';
import type { AnalysisReport, FolderNode, Repository, RepositoryFile } from '../types/studio';
import { ModeBadge, SectionHeader } from '../components/StatusBadges';

interface Props {
  selectedRepo: Repository | undefined;
}

function TreeNodeView({ node, depth = 0 }: { node: FolderNode; depth?: number }) {
  return (
    <div style={{ paddingLeft: depth * 12 }} className="text-xs">
      <div className="flex items-center gap-1.5 py-1 text-slate-300">
        {node.type === 'dir' ? (
          <Folder className="h-3.5 w-3.5 text-cyan-400 shrink-0" />
        ) : (
          <FileCode className="h-3.5 w-3.5 text-slate-400 shrink-0" />
        )}
        <span className="truncate font-mono">{node.name}</span>
      </div>
      {node.children?.map((child, idx) => (
        <TreeNodeView key={`${child.name}-${idx}`} node={child} depth={depth + 1} />
      ))}
    </div>
  );
}

export function RepositoryIntelligence({ selectedRepo }: Props) {
  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [files, setFiles] = useState<RepositoryFile[]>([]);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    if (!selectedRepo) return;
    setLoading(true);
    try {
      const [rep, fls] = await Promise.all([
        api.getAnalysis(selectedRepo.id),
        api.listFiles(selectedRepo.id),
      ]);
      setReport(rep);
      setFiles(fls);
    } catch {
      setReport(null);
      setFiles([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedRepo?.id]);

  const handleReanalyze = async () => {
    if (!selectedRepo) return;
    setLoading(true);
    try {
      const rep = await api.analyzeRepository(selectedRepo.id);
      const fls = await api.listFiles(selectedRepo.id);
      setReport(rep);
      setFiles(fls);
    } finally {
      setLoading(false);
    }
  };

  if (!selectedRepo) {
    return (
      <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-400">
        Select or import a repository to inspect its architecture and AST intelligence.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title={`Repository Intelligence — ${selectedRepo.name}`}
        subtitle="AST symbol extraction, language composition, dependency manifests, and detected engineering opportunities."
        action={
          <button
            onClick={handleReanalyze}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Re-run AST Analysis
          </button>
        }
      />

      {report && (
        <>
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                Architecture Summary
              </span>
              <ModeBadge mode={report.ai_mode} />
            </div>
            <p className="text-sm text-slate-200 leading-relaxed">{report.architecture_summary}</p>
            <div className="flex flex-wrap gap-2 pt-1">
              {selectedRepo.frameworks_json.map((fw) => (
                <span
                  key={fw}
                  className="rounded-md bg-violet-500/15 border border-violet-500/30 px-2.5 py-0.5 text-xs text-violet-200"
                >
                  {fw}
                </span>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="glass-card rounded-2xl p-5">
              <h3 className="text-sm font-semibold text-white mb-3">Folder Structure</h3>
              <div className="max-h-80 overflow-y-auto pr-2">
                {report.folder_structure && <TreeNodeView node={report.folder_structure} />}
              </div>
            </div>

            <div className="glass-card rounded-2xl p-5 space-y-4">
              <h3 className="text-sm font-semibold text-white">Languages &amp; Symbols</h3>
              <div className="space-y-2">
                {Object.entries(report.languages).map(([lang, lines]) => (
                  <div key={lang} className="flex items-center justify-between text-xs">
                    <span className="text-slate-300">{lang}</span>
                    <span className="font-mono text-cyan-300">{lines} lines</span>
                  </div>
                ))}
              </div>
              <div className="border-t border-slate-800 pt-3 grid grid-cols-2 gap-2 text-xs">
                <div className="rounded-lg bg-slate-900/70 p-2.5">
                  <div className="text-slate-400">Classes</div>
                  <div className="text-lg font-bold text-white">{report.symbols_summary.total_classes}</div>
                </div>
                <div className="rounded-lg bg-slate-900/70 p-2.5">
                  <div className="text-slate-400">Functions</div>
                  <div className="text-lg font-bold text-white">{report.symbols_summary.total_functions}</div>
                </div>
                <div className="rounded-lg bg-slate-900/70 p-2.5">
                  <div className="text-slate-400">Source Files</div>
                  <div className="text-lg font-bold text-white">{report.symbols_summary.source_files}</div>
                </div>
                <div className="rounded-lg bg-slate-900/70 p-2.5">
                  <div className="text-slate-400">Test Files</div>
                  <div className="text-lg font-bold text-white">{report.symbols_summary.test_files}</div>
                </div>
              </div>
            </div>

            <div className="glass-card rounded-2xl p-5">
              <h3 className="text-sm font-semibold text-white mb-3">Dependencies ({report.dependencies.length})</h3>
              <div className="max-h-80 overflow-y-auto space-y-2">
                {report.dependencies.length === 0 ? (
                  <p className="text-xs text-slate-400">No dependency manifests detected.</p>
                ) : (
                  report.dependencies.map((d, i) => (
                    <div
                      key={`${d.name}-${i}`}
                      className="flex items-center justify-between rounded-lg bg-slate-900/70 px-3 py-2 text-xs"
                    >
                      <span className="font-mono text-slate-200">{d.spec}</span>
                      <span className="text-[10px] uppercase text-cyan-400">{d.ecosystem}</span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="glass-card rounded-2xl p-5">
              <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-400" />
                Detected Engineering Opportunities ({report.opportunities.length})
              </h3>
              <div className="max-h-80 overflow-y-auto space-y-2.5">
                {report.opportunities.map((opp, idx) => (
                  <div key={idx} className="rounded-xl border border-slate-800 bg-slate-900/70 p-3 text-xs">
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-mono text-cyan-300">
                        {opp.file || 'repo'} {opp.symbol ? `· ${opp.symbol}` : ''}
                      </span>
                      <span className="uppercase text-[10px] px-2 py-0.5 rounded bg-amber-500/15 text-amber-300">
                        {opp.severity}
                      </span>
                    </div>
                    <p className="text-slate-300">{opp.detail}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="glass-card rounded-2xl p-5">
              <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
                <Code className="h-4 w-4 text-blue-400" />
                AST File Metrics ({files.length})
              </h3>
              <div className="max-h-80 overflow-y-auto space-y-2">
                {files.map((f) => (
                  <div
                    key={f.id}
                    className="flex items-center justify-between rounded-lg bg-slate-900/70 px-3 py-2 text-xs"
                  >
                    <div className="truncate pr-3">
                      <span className="font-mono text-slate-200">{f.relative_path}</span>
                      <span className="ml-2 text-slate-500">
                        ({f.symbols.functions?.length || 0} fn, {f.symbols.classes?.length || 0} cls)
                      </span>
                    </div>
                    <span className="font-mono text-violet-300 shrink-0">C={f.complexity_score}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
