import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  Award,
  BarChart3,
  Bot,
  CheckCircle2,
  Code2,
  Cpu,
  Download,
  FlaskConical,
  FolderGit2,
  History,
  LayoutDashboard,
  ListChecks,
  Menu,
  Settings,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  X,
} from 'lucide-react';
import { BACKEND_ORIGIN } from '../services/api';
import type { Repository, SystemHealth } from '../types/studio';
import { ModeBadge } from './StatusBadges';

interface LayoutProps {
  health: SystemHealth | null;
  repos: Repository[];
  selectedRepoId: string;
  onSelectRepo: (id: string) => void;
  children: React.ReactNode;
}

const NAV_GROUPS = [
  {
    label: 'Core Command',
    items: [
      { to: '/', label: 'Command Center', icon: LayoutDashboard },
      { to: '/import', label: 'Repository Import', icon: UploadCloud },
      { to: '/intelligence', label: 'Repo Intelligence', icon: FolderGit2 },
    ],
  },
  {
    label: 'AI Task Factory',
    items: [
      { to: '/agents', label: 'AI Agent Control', icon: Bot },
      { to: '/tasks', label: 'Task Factory', icon: ListChecks },
      { to: '/workspace', label: 'Code Workspace', icon: Code2 },
    ],
  },
  {
    label: 'Verification & Quality',
    items: [
      { to: '/tests', label: 'Test Intelligence', icon: FlaskConical },
      { to: '/validation', label: 'Validation Center', icon: CheckCircle2 },
      { to: '/auditor', label: 'Quality Auditor', icon: ShieldCheck },
      { to: '/benchmark', label: 'Benchmark Arena', icon: Award },
    ],
  },
  {
    label: 'Telemetry & Admin',
    items: [
      { to: '/analytics', label: 'Analytics Dashboard', icon: BarChart3 },
      { to: '/history', label: 'Execution History', icon: History },
      { to: '/settings', label: 'Settings & API', icon: Settings },
    ],
  },
];

export function Layout({ health, repos, selectedRepoId, onSelectRepo, children }: LayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-4 py-5 border-b border-slate-800/80">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 via-cyan-400 to-violet-600 shadow-lg shadow-blue-500/25">
          <Cpu className="h-5 w-5 text-white" />
        </div>
        <div>
          <div className="text-sm font-bold tracking-wider text-white">TEAM_BSR</div>
          <div className="text-[11px] font-medium text-cyan-400 tracking-widest">CODE STUDIO</div>
        </div>
      </div>

      <div className="px-3 py-3 border-b border-slate-800/60">
        <label className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
          Active Repository
        </label>
        <select
          value={selectedRepoId}
          onChange={(e) => onSelectRepo(e.target.value)}
          className="w-full rounded-lg bg-slate-900/90 border border-slate-700/80 px-2.5 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
        >
          {repos.length === 0 && <option value="">No repository imported</option>}
          {repos.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name} ({r.primary_language || r.source_type})
            </option>
          ))}
        </select>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="px-2.5 mb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
              {group.label}
            </div>
            <div className="space-y-1">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/'}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-all ${
                        isActive
                          ? 'bg-gradient-to-r from-blue-600/25 to-violet-600/20 text-cyan-300 border border-cyan-500/30 shadow-sm'
                          : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/50 border border-transparent'
                      }`
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-3 border-t border-slate-800/80 space-y-2">
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-400">AI Engine</span>
          <ModeBadge mode={health?.ai_mode} />
        </div>
        <div className="flex items-center justify-between text-[11px] text-slate-500">
          <span>Sandbox</span>
          <span
            className="text-slate-300 font-mono"
            title={
              health?.docker_available
                ? 'Containerized execution via Docker'
                : 'Isolated temp-dir subprocess fallback (Docker not detected on host)'
            }
          >
            {health?.docker_available ? 'Docker Container' : 'Subprocess Fallback'}
          </span>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#060913] text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 glass-panel border-r border-slate-800/80 z-30">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64 bg-[#0b1120] border-r border-slate-800 h-full z-10">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-4 right-3 text-slate-400 hover:text-white"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 glass-panel border-b border-slate-800/80 px-4 sm:px-6 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-lg bg-slate-800/80 text-slate-300"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-xs text-slate-400">
              <Activity className="h-3.5 w-3.5 text-cyan-400" />
              <span className="hidden sm:inline">Engineering Benchmark Pipeline</span>
              {health?.demo_mode && (
                <span className="inline-flex items-center gap-1 rounded-md bg-amber-500/10 border border-amber-500/30 px-2 py-0.5 text-[11px] text-amber-300">
                  <Sparkles className="h-3 w-3" />
                  DEMO MODE (Deterministic AST + Real Sandbox Pytest)
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3 text-xs">
            <a
              href={`${BACKEND_ORIGIN}/docs`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-slate-900/70 px-2.5 py-1.5 text-slate-300 hover:border-cyan-500/50 hover:text-white transition"
            >
              <Download className="h-3.5 w-3.5 text-cyan-400" />
              <span className="hidden sm:inline">Swagger API</span>
            </a>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
