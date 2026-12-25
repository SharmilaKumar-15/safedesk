// Every call to the backend, with the types it returns.

export type Status = "queued" | "running" | "waiting_approval" | "completed" | "failed";
export type Mode = "allow" | "ask" | "block";
export type Values = Record<string, string | number | boolean>;

export interface Business {
  slug: string;
  name: string;
  industry: string;
  welcome: string;
  suggestions: string[];
}
export interface DemoLogins {
  simulated_model: boolean;
  businesses: { slug: string; name: string; industry: string; staff: string; key: string }[];
}
export interface Me {
  name: string;
  business: { name: string; slug: string; industry: string };
}
export interface ChatMessage {
  id: number;
  role: "customer" | "agent";
  text: string;
  sources: { title: string }[];
}
export interface Conversation {
  id: string;
  typing: boolean;
  messages: ChatMessage[];
}
export interface Approval {
  id: string;
  run_id: string;
  action: string;
  arguments: Values;
  reason: string;
  status: string;
  decided_by: string | null;
  decided_at: string | null;
  note: string | null;
  created_at: string;
  customer: { name: string; email: string };
  message: string;
}
export interface Run {
  id: string;
  customer: string;
  message: string;
  status: Status;
  error: string | null;
  llm_calls: number;
  tokens: number;
  cost_usd: string;
  created_at: string;
}
export interface Step {
  id: number;
  kind: "search" | "model" | "rule" | "approval" | "action" | "reply" | "error";
  title: string;
  detail: Record<string, any>;
  duration_ms: number | null;
  created_at: string;
}
export interface RunDetail extends Run {
  steps: Step[];
  waiting: { id: string; action: string; arguments: Values; reason: string }[];
}
export interface HelpDocument {
  id: string;
  title: string;
  content: string;
  chunks: number;
}
export interface SearchResult {
  title: string;
  text: string;
  score: number;
}
export interface Rule {
  mode: Mode;
  limit_field: string | null;
  limit_value: number | null;
}
export interface Action extends Rule {
  id: string;
  name: string;
  description: string;
  method: string;
  url: string;
  parameters: { properties: Record<string, { type: string; description?: string }> };
  has_authorization: boolean;
}
export interface NewAction extends Rule {
  name: string;
  description: string;
  method: string;
  url: string;
  parameters: { name: string; type: string; description: string; required: boolean }[];
  authorization: string | null;
}
export interface Overview {
  days: { date: string; runs: number; cost_usd: number }[];
  total_runs: number;
  without_person_percent: number | null;
  waiting: number;
  failed: number;
  cost_today_usd: number;
  daily_budget_usd: string;
  outcomes: Record<string, number>;
}

const KEY = "safedesk-staff-key";
export const session = {
  get: () => sessionStorage.getItem(KEY),
  set: (key: string) => sessionStorage.setItem(KEY, key),
  clear: () => sessionStorage.removeItem(KEY),
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: { "Content-Type": "application/json", "X-Staff-Key": session.get() ?? "" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Cannot reach SafeDesk. Check that the server is running.");
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    const message = Array.isArray(detail) ? detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join(". ") : detail;
    throw new ApiError(response.status, message ?? `The server answered with status ${response.status}.`);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

const get = <T>(path: string) => request<T>("GET", path);
const post = <T>(path: string, body: unknown = {}) => request<T>("POST", path, body);

export const api = {
  demoLogins: () => get<DemoLogins>("/demo/logins"),
  me: () => get<Me>("/me"),

  business: (slug: string) => get<Business>(`/businesses/${slug}`),
  startChat: (slug: string, name: string, email: string) =>
    post<{ id: string }>(`/businesses/${slug}/conversations`, { name, email }),
  conversation: (id: string) => get<Conversation>(`/conversations/${id}`),
  sendMessage: (id: string, text: string) => post<{ run_id: string }>(`/conversations/${id}/messages`, { text }),

  approvals: (show: "waiting" | "decided") => get<Approval[]>(`/approvals?show=${show}`),
  decide: (id: string, approve: boolean, note: string) => post(`/approvals/${id}/decision`, { approve, note }),

  runs: (conversationId?: string) => get<Run[]>(`/runs${conversationId ? `?conversation_id=${conversationId}` : ""}`),
  run: (id: string) => get<RunDetail>(`/runs/${id}`),
  retryRun: (id: string) => post(`/runs/${id}/retry`),

  documents: () => get<HelpDocument[]>("/documents"),
  addDocument: (title: string, content: string) => post("/documents", { title, content }),
  deleteDocument: (id: string) => request("DELETE", `/documents/${id}`),
  search: (question: string) => get<SearchResult[]>(`/documents/search?q=${encodeURIComponent(question)}`),

  actions: () => get<Action[]>("/actions"),
  addAction: (action: NewAction) => post("/actions", action),
  changeRule: (id: string, rule: Rule) => request<Action>("PATCH", `/actions/${id}`, rule),
  deleteAction: (id: string) => request("DELETE", `/actions/${id}`),

  overview: () => get<Overview>("/overview"),
};
