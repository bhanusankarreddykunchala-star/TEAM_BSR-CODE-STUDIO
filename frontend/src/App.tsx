import React, { useCallback, useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { api } from './services/api';
import type {
  AgentHistoryItem,
  AnalyticsOverview,
  BenchmarkTask,
  Repository,
  SystemHealth,
} from './types/studio';
import { CommandCenter } from './pages/CommandCenter';
import { RepositoryImport } from './pages/RepositoryImport';
import { RepositoryIntelligence } from './pages/RepositoryIntelligence';
import { AgentControlCenter } from './pages/AgentControlCenter';
import { TaskFactory } from './pages/TaskFactory';
import { TaskDetails } from './pages/TaskDetails';
import { CodeWorkspace } from './pages/CodeWorkspace';
import { TestIntelligence } from './pages/TestIntelligence';
import { ValidationCenter } from './pages/ValidationCenter';
import { BenchmarkArena } from './pages/BenchmarkArena';
import { QualityAuditor } from './pages/QualityAuditor';
import { AnalyticsDashboard } from './pages/AnalyticsDashboard';
import { ExecutionHistory } from './pages/ExecutionHistory';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [repos, setRepos] = useState<Repository[]>([]);
  const [selectedRepoId, setSelectedRepoId] = useState<string>('');
  const [tasks, setTasks] = useState<BenchmarkTask[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [history, setHistory] = useState<AgentHistoryItem[]>([]);
  const [backendError, setBackendError] = useState<string>('');

  const refreshAll = useCallback(async () => {
    try {
      const [h, r, t, a, hist] = await Promise.all([
        api.getHealth(),
        api.listRepositories(),
        api.listTasks(),
        api.getAnalytics(),
        api.listHistory(100),
      ]);
      setHealth(h);
      setRepos(r);
      setTasks(t);
      setAnalytics(a);
      setHistory(hist);
      setBackendError('');
      setSelectedRepoId((prev) => (prev && r.some((item) => item.id === prev) ? prev : r[0]?.id || ''));
    } catch (err) {
      setBackendError(
        err instanceof Error
          ? `Backend connection issue: ${err.message}`
          : 'Unable to reach TEAM_BSR CODE STUDIO backend.'
      );
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const selectedRepo = repos.find((r) => r.id === selectedRepoId) || repos[0];

  return (
    <BrowserRouter>
      <Layout
        health={health}
        repos={repos}
        selectedRepoId={selectedRepo?.id || ''}
        onSelectRepo={setSelectedRepoId}
      >
        {backendError && (
          <div className="mb-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200 flex items-center justify-between">
            <span>{backendError}</span>
            <button onClick={refreshAll} className="underline hover:text-white">
              Retry
            </button>
          </div>
        )}
        <Routes>
          <Route
            path="/"
            element={
              <CommandCenter
                health={health}
                repos={repos}
                selectedRepo={selectedRepo}
                tasks={tasks}
                analytics={analytics}
                onRefresh={refreshAll}
                onSelectRepo={setSelectedRepoId}
              />
            }
          />
          <Route
            path="/import"
            element={
              <RepositoryImport
                repos={repos}
                onRefresh={refreshAll}
                onSelectRepo={setSelectedRepoId}
              />
            }
          />
          <Route
            path="/intelligence"
            element={<RepositoryIntelligence selectedRepo={selectedRepo} />}
          />
          <Route
            path="/agents"
            element={
              <AgentControlCenter
                selectedRepo={selectedRepo}
                tasks={tasks}
                history={history}
                onRefresh={refreshAll}
              />
            }
          />
          <Route
            path="/tasks"
            element={<TaskFactory selectedRepo={selectedRepo} tasks={tasks} onRefresh={refreshAll} />}
          />
          <Route path="/tasks/:taskId" element={<TaskDetails onRefresh={refreshAll} />} />
          <Route path="/workspace" element={<CodeWorkspace selectedRepo={selectedRepo} />} />
          <Route path="/tests" element={<TestIntelligence tasks={tasks} onRefresh={refreshAll} />} />
          <Route path="/validation" element={<ValidationCenter tasks={tasks} onRefresh={refreshAll} />} />
          <Route path="/benchmark" element={<BenchmarkArena tasks={tasks} />} />
          <Route path="/auditor" element={<QualityAuditor tasks={tasks} onRefresh={refreshAll} />} />
          <Route path="/analytics" element={<AnalyticsDashboard analytics={analytics} />} />
          <Route path="/history" element={<ExecutionHistory history={history} />} />
          <Route path="/settings" element={<SettingsPage onRefresh={refreshAll} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;
