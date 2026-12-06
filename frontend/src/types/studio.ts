export interface SystemHealth {
  status: string;
  app_name: string;
  version: string;
  ai_mode: 'gemini' | 'demo';
  demo_mode: boolean;
  gemini_model: string;
  has_gemini_key: boolean;
  docker_available: boolean;
  database_dialect: string;
}

export interface Repository {
  id: string;
  name: string;
  source_type: 'github' | 'zip' | 'sample';
  source_url: string | null;
  default_branch: string;
  commit_hash: string | null;
  status: string;
  primary_language: string | null;
  total_files: number;
  total_lines: number;
  languages_json: Record<string, number>;
  frameworks_json: string[];
  summary: string | null;
  created_at: string;
  updated_at: string;
}

export interface RepositoryFile {
  id: string;
  relative_path: string;
  language: string;
  extension: string;
  size_bytes: number;
  line_count: number;
  is_test: boolean;
  symbols: {
    classes?: Array<{ name: string; lineno?: number; methods?: Array<{ name: string; complexity?: number }> }>;
    functions?: Array<{ name: string; lineno?: number; args?: string[]; complexity?: number; has_docstring?: boolean }>;
  };
  imports: string[];
  complexity_score: number;
}

export interface AnalysisReport {
  id: string;
  repository_id: string;
  ai_mode: string;
  architecture_summary: string;
  languages: Record<string, number>;
  dependencies: Array<{ name: string; spec: string; ecosystem: string }>;
  folder_structure: FolderNode;
  symbols_summary: {
    total_classes: number;
    total_functions: number;
    source_files: number;
    test_files: number;
    test_to_source_ratio: number;
  };
  opportunities: Array<{
    type: string;
    file?: string;
    symbol?: string;
    line?: number;
    severity: string;
    detail: string;
  }>;
  metrics: Record<string, unknown>;
  created_at: string;
}

export interface FolderNode {
  name: string;
  type: 'dir' | 'file';
  path?: string;
  children?: FolderNode[];
}

export interface BenchmarkTask {
  id: string;
  repository_id: string;
  repository_name: string;
  title: string;
  slug: string;
  category: string;
  difficulty: 'easy' | 'medium' | 'hard' | string;
  status: string;
  ai_mode: string;
  problem_statement: string;
  expected_behavior: string;
  acceptance_criteria: string[];
  target_files: string[];
  tags: string[];
  estimated_minutes: number;
  quality_score: number | null;
  test_count: number;
  has_solution: boolean;
  validation_status: string | null;
  validation_pass_rate: number | null;
  audit_verdict: string | null;
  created_at: string;
  updated_at: string;
  latest_solution?: {
    id: string;
    ai_mode: string;
    summary: string;
    implementation_notes: string;
    modified_files: Array<{ path: string; original: string; content: string }>;
    diff_text: string;
    created_at: string;
  } | null;
  test_cases?: TestCaseItem[];
  executions?: ExecutionResultItem[];
  latest_validation?: ValidationItem | null;
  latest_audit?: AuditItem | null;
}

export interface TestCaseItem {
  id: string;
  name: string;
  test_type: string;
  file_path: string;
  description: string;
  code: string;
  ai_mode: string;
  created_at?: string;
}

export interface ExecutionResultItem {
  id: string;
  sandbox_engine: string;
  target_mode: string;
  status: string;
  exit_code: number;
  total_tests: number;
  passed_tests: number;
  failed_tests: number;
  duration_ms: number;
  stdout: string;
  stderr: string;
  test_outcomes: Array<{ nodeid: string; status: string }>;
  created_at: string;
}

export interface ValidationItem {
  id: string;
  task_id?: string;
  task_title?: string;
  overall_status: string;
  pass_rate: number;
  criteria_results: Array<{ index: number; criterion: string; verified: boolean; evidence: string }>;
  failures: Array<{ nodeid: string; status: string }>;
  regression_status: string;
  summary: string;
  sandbox_engine?: string;
  duration_ms?: number;
  stdout?: string;
  created_at: string;
}

export interface AuditItem {
  id: string;
  task_id?: string;
  task_title?: string;
  ai_mode: string;
  overall_score: number;
  realism_score: number;
  clarity_score: number;
  difficulty_calibration_score: number;
  ambiguity_score: number;
  reproducibility_score: number;
  verdict: string;
  findings: Array<{ criterion: string; status: string; detail: string }>;
  recommendations: string[];
  summary: string;
  created_at: string;
}

export interface ExportArtifact {
  id: string;
  repository_id: string;
  task_id: string;
  export_format: string;
  file_name: string;
  size_bytes: number;
  checksum_sha256: string;
  download_url: string;
  created_at: string;
}

export interface AgentHistoryItem {
  id: string;
  repository_id: string | null;
  task_id: string | null;
  pipeline_run_id: string | null;
  agent_name: string;
  stage: string;
  status: string;
  ai_mode: string;
  model_used: string;
  duration_ms: number;
  input_payload: Record<string, unknown>;
  output_payload: Record<string, unknown>;
  error_message: string | null;
  created_at: string;
}

export interface AnalyticsOverview {
  counts: {
    repositories: number;
    tasks: number;
    test_cases: number;
    validations: number;
    audits: number;
    exports: number;
    agent_executions: number;
  };
  averages: {
    quality_score: number;
    validation_pass_rate: number;
  };
  tasks_by_difficulty: Array<{ name: string; count: number }>;
  tasks_by_status: Array<{ name: string; count: number }>;
  languages_distribution: Array<{ name: string; lines: number }>;
  agent_performance: Array<{ agent: string; runs: number; avg_ms: number }>;
}

export interface AppSettings {
  ai_provider: string;
  effective_ai_mode: 'gemini' | 'demo';
  demo_mode: boolean;
  gemini_model: string;
  has_gemini_key: boolean;
  gemini_key_masked: string;
  sandbox_mode: string;
  sandbox_timeout_seconds: number;
  docker_available: boolean;
  database_url_masked: string;
}
