import type {
  AgentHistoryItem,
  AnalysisReport,
  AnalyticsOverview,
  AppSettings,
  AuditItem,
  BenchmarkTask,
  ExportArtifact,
  Repository,
  RepositoryFile,
  SystemHealth,
  TestCaseItem,
  ValidationItem,
} from '../types/studio';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
export const BACKEND_ORIGIN = API_BASE.replace(/\/api\/v1\/?$/, '');

export async function triggerArtifactDownload(downloadUrl: string, fileName: string): Promise<void> {
  const res = await fetch(`${BACKEND_ORIGIN}${downloadUrl}`);
  if (!res.ok) {
    throw new Error(`Download failed (HTTP ${res.status})`);
  }
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = objectUrl;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers || {}),
    },
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || JSON.stringify(errBody);
    } catch {
      detail = await res.text();
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<SystemHealth>('/health'),

  // Repositories
  listRepositories: () => request<Repository[]>('/repositories'),
  getRepository: (id: string) => request<Repository>(`/repositories/${id}`),
  deleteRepository: (id: string) => request<{ deleted: string }>(`/repositories/${id}`, { method: 'DELETE' }),
  importGitHub: (payload: { url: string; branch?: string; name?: string }) =>
    request<{ repository: Repository; analysis_report_id: string }>('/repositories/import/github', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  importZip: (file: File, name?: string) => {
    const fd = new FormData();
    fd.append('file', file);
    if (name) fd.append('name', name);
    return request<{ repository: Repository; analysis_report_id: string }>('/repositories/import/zip', {
      method: 'POST',
      body: fd,
    });
  },
  importSample: (sample_name = 'taskflow_engine') =>
    request<{ repository: Repository; analysis_report_id: string }>('/repositories/import/sample', {
      method: 'POST',
      body: JSON.stringify({ sample_name }),
    }),

  // Analysis & Files
  analyzeRepository: (repoId: string) =>
    request<AnalysisReport>(`/repositories/${repoId}/analyze`, { method: 'POST' }),
  getAnalysis: (repoId: string) => request<AnalysisReport>(`/repositories/${repoId}/analysis`),
  listFiles: (repoId: string) => request<RepositoryFile[]>(`/repositories/${repoId}/files`),
  readFile: (repoId: string, path: string) =>
    request<{ path: string; content: string; line_count: number }>(
      `/repositories/${repoId}/file?path=${encodeURIComponent(path)}`
    ),
  saveFile: (repoId: string, path: string, content: string) =>
    request<{ saved: string; line_count: number }>(`/repositories/${repoId}/file`, {
      method: 'PUT',
      body: JSON.stringify({ path, content }),
    }),
  runRepoTests: (repoId: string, override_files: Array<{ path: string; content: string }> = []) =>
    request<{
      sandbox_engine: string;
      status: string;
      exit_code: number;
      total_tests: number;
      passed_tests: number;
      failed_tests: number;
      duration_ms: number;
      stdout: string;
      stderr: string;
    }>(`/repositories/${repoId}/run-tests`, {
      method: 'POST',
      body: JSON.stringify({ override_files }),
    }),

  // Pipeline & Tasks
  runPipeline: (repoId: string, task_count = 3, auto_export = true) =>
    request<{
      pipeline_run_id: string;
      repository_id: string;
      analysis_report_id: string;
      steps_completed: string[];
      tasks: Array<{
        task_id: string;
        title: string;
        status: string;
        execution_status: string;
        pass_rate: number;
        quality_score: number;
        verdict: string;
      }>;
    }>(`/repositories/${repoId}/pipeline`, {
      method: 'POST',
      body: JSON.stringify({ task_count, auto_export }),
    }),
  generateTasks: (repoId: string, count = 3) =>
    request<BenchmarkTask[]>(`/repositories/${repoId}/tasks/generate`, {
      method: 'POST',
      body: JSON.stringify({ count }),
    }),
  listTasks: (repositoryId?: string) =>
    request<BenchmarkTask[]>(repositoryId ? `/tasks?repository_id=${repositoryId}` : '/tasks'),
  getTask: (taskId: string) => request<BenchmarkTask>(`/tasks/${taskId}`),
  generateSolution: (taskId: string) =>
    request(`/tasks/${taskId}/solution`, { method: 'POST' }),
  generateTests: (taskId: string) =>
    request<TestCaseItem[]>(`/tasks/${taskId}/tests`, { method: 'POST' }),
  validateTask: (taskId: string) =>
    request(`/tasks/${taskId}/validate`, { method: 'POST' }),
  auditTask: (taskId: string) =>
    request<AuditItem>(`/tasks/${taskId}/audit`, { method: 'POST' }),

  // Exports, Validations, Audits, History, Analytics
  exportTask: (taskId: string, format: 'json' | 'zip' | 'markdown') =>
    request<ExportArtifact>(`/tasks/${taskId}/export`, {
      method: 'POST',
      body: JSON.stringify({ format }),
    }),
  getTaskBundle: (taskId: string) => request<Record<string, unknown>>(`/tasks/${taskId}/bundle`),
  listExports: () => request<ExportArtifact[]>('/exports'),
  listValidations: () => request<ValidationItem[]>('/validations'),
  listAudits: () => request<AuditItem[]>('/audits'),
  listHistory: (limit = 100) => request<AgentHistoryItem[]>(`/history?limit=${limit}`),
  getAnalytics: () => request<AnalyticsOverview>('/analytics/overview'),

  // Settings
  getSettings: () => request<AppSettings>('/settings'),
  updateSettings: (payload: {
    ai_provider?: string;
    gemini_model?: string;
    gemini_api_key?: string;
    clear_api_key?: boolean;
    sandbox_mode?: string;
    sandbox_timeout_seconds?: number;
  }) =>
    request<AppSettings>('/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  testAiConnection: () =>
    request<{ connected: boolean; mode: string; model: string; latency_ms?: number; message: string }>(
      '/settings/test-ai',
      { method: 'POST' }
    ),
};
