/* The engine contract: docs/API.md. */
export type ModelKey = "qwen4" | "glimmer" | "d3";
export interface Config {
  limit_s: number;
  cutoff: number;
  models: { key: ModelKey; name: string; role: string; live: boolean; standin?: string }[];
  examples: { prompt: string; level: "simple" | "medium" | "hard"; label: string }[];
  prices: Record<string, { in: number; out: number }>;
  /** Design guides the planner can pick from. */
  skills?: Record<string, { title: string; when: string; text: string }>;
}
export type Status = "queued" | "running" | "done" | "issues" | "failed" | "stopped";
export interface Build {
  id: string; prompt: string; title: string | null; status: Status; error: string | null;
  queue_position: number | null;
  created: number; started: number | null; ended: number | null;
  limit_s: number;
  brief: { name: string; summary: string; features: string[] } | null;
  design?: { palette: string; shape: string; layout: string; focus: string; components: string[]; details: string[]; empty: string; colours: Record<string, string> } | null;
  steps: Step[];
  requests: Req[];
  version: number;
  versions: { n: number; note: string }[];
  checks: Check[];
  rules: Rule[];
  totals: { ms: number; calls: number; tokens_in: number; tokens_out: number; d3_questions: number; cost_usd: number;
            by_model: { key: string; name: string; calls: number; tokens_in: number; tokens_out: number; ms: number; cost_usd: number }[] };
  savings: Savings;
}
export interface Step {
  id: number; kind: "brief" | "design" | "write" | "check" | "fix" | "change" | "done";
  round: number;
  status: "running" | "done" | "failed" | "stopped";
  title: string;
  reason: string;
  started: number; ms: number | null;
  call: null | { model: "qwen4" | "glimmer"; name: string; standin: string | null; route: string;
                 tokens_in: number; tokens_out: number; ttft_ms: number | null; tok_s: number | null; cost_usd: number };
  decisions: Decision[];
  /** What the step was about: features, failed checks, results. */
  notes?: { text: string; status?: string }[];
  /** Keys of the design guides this step picked or used. */
  skills?: string[];
}
/** One D3 answer. `how` is missing on builds made before it was recorded. */
export interface Decision {
  question: string; answer: string; p: number; ms: number; at?: number;
  how?: { asked: string; read: string; kind: string; options: { name: string; p: number; text: string }[]; zones: { to: number; name: string }[] } | null;
}
export type Op = "brief" | "design" | "write" | "change" | "change_again" | "test" | "referee" | "recheck" | "fix_look" | "fix_code" | "fix_hard";
/** One request to the router, and what it decided. */
export interface Req {
  id: number; step: number; round: number; op: Op; at: number; ms: number | null;
  status: "routing" | "answering" | "done" | "failed" | "stopped";
  route: string | null; model: "qwen4" | "glimmer" | null; standin: string | null;
  score: number | null; thinking: boolean; route_ms: number | null; ttft_ms: number | null; tok_s: number | null;
  tokens_in: number; tokens_out: number; cached?: number | null; cost_usd: number;
}
/** Against Glimmer for every request. Cost: same tokens at list prices. Time: null until Glimmer's own speed is known. */
export interface Savings { usd: number; baseline_usd: number; cost_pct: number | null; ms: number; baseline_ms: number | null; time_pct: number | null }
export type ReqLite = Pick<Req, "op" | "route" | "model" | "standin" | "status" | "ms" | "tokens_in" | "tokens_out" | "cached" | "route_ms" | "ttft_ms" | "tok_s">;
export interface Session { since: number; builds: number; d3_questions: number; d3_ms: number | null; requests: ReqLite[]; savings: Savings }
export interface Check { id: string; group: "works" | "does"; text: string; status: "pending" | "pass" | "fail" | "unsure"; evidence: string; by: "code" | "d3"; fixed: boolean }
export interface Rule { id: string; text: string; status: "pending" | "pass" | "fail" | "unsure" | "cant_check"; evidence: string; by: "code" | "d3" | null; fixed: boolean }
export interface BuildRow { id: string; prompt: string; title: string | null; status: Status; created: number; ms: number | null }
export type Files = Record<string, string>;
export interface RuleOk { text: string; how: string }
