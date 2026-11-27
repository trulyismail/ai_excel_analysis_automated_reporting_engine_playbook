export type Metric = string | number | null;
export interface Report {
  start: string; end: string; rows: number; currency: string; profile_name: string;
  metrics: Record<string, Metric>;
  months: { name: string; revenue: Metric; cost: Metric; profit: Metric }[];
  products: Report['months'];
  narrative: { text: string; metric: string }[];
  observations: string[]; warnings: string[]; ai_status: string; ai_notice?: string; source_hash?: string;
}
export interface Job { id: string; filename: string; status: string; email_status: string; created: number; error?: string; result?: Report | null }
export interface Usage {
  timezone: string; daily_requests: number; monthly_requests: number; accounted_tokens: number; confirmed_tokens: number; reserved_tokens: number;
  daily_limit: number; monthly_limit: number; token_limit: number;
  recent: { created: number; model: string; status: string; total_tokens: number | null; reserved_tokens: number }[];
  provider: { at: number; model: string; headers: Record<string, string> } | null;
}
export interface WorkspaceData {
  account: string; private_workspace: boolean;
  jobs: Job[]; csrf: string; submission: string; upload_mb: number; max_rows: number; worker: boolean;
  dashboard: { total: number; complete: number; active: number; failed: number; result: Report | null; latest: Job | null };
  usage: Usage;
  readiness: { ai: boolean; email: boolean; email_issue: string; auth_mode: string };
  operations: { worker: boolean; production: boolean; secure_cookies: boolean; hashed_password: boolean; allowlist: string[]; backup: Record<string, unknown> | null; timezone: string; timeout: number };
}
