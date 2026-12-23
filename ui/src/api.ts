import type { Build, BuildRow, Config, Files, RuleOk, Session } from "./types";

export class Unreachable extends Error { constructor() { super("Can't reach the engine."); } }

async function call<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, init?.json === undefined ? init : { ...init, headers: { "Content-Type": "application/json" }, body: JSON.stringify(init.json) });
  } catch { throw new Unreachable(); }
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    if (body?.error) throw Object.assign(new Error(String(body.error)), { status: res.status });
    if (res.status >= 500) throw new Unreachable();  // the dev proxy answers 500 when the engine is down
    throw Object.assign(new Error(res.status === 409 ? "Wait for the current work to finish." : `Request failed (${res.status}).`), { status: res.status });
  }
  if (body === null) throw new Unreachable();
  return body as T;
}

const b = (id: string) => `/api/builds/${encodeURIComponent(id)}`;
export const api = {
  config: () => call<Config>("/api/config"),
  session: () => call<Session>("/api/session"),
  newSession: () => call<Session>("/api/session/new", { method: "POST" }),
  builds: () => call<BuildRow[]>("/api/builds"),
  build: (id: string) => call<Build>(b(id)),
  create: (prompt: string, rules: string[]) => call<Build>("/api/builds", { method: "POST", json: { prompt, rules } }),
  files: (id: string, v: number) => call<Files>(`${b(id)}/files?v=${v}`),
  change: (id: string, text: string) => call<Build>(`${b(id)}/change`, { method: "POST", json: { text } }),
  addRule: (id: string, text: string) => call<Build>(`${b(id)}/rules`, { method: "POST", json: { text } }),
  removeRule: (id: string, rule: string) => call<Build>(`${b(id)}/rules/${encodeURIComponent(rule)}`, { method: "DELETE" }),
  stop: (id: string) => call<Build>(`${b(id)}/stop`, { method: "POST" }),
  checkRule: (text: string, have: string[]) => call<RuleOk>("/api/rules/check", { method: "POST", json: { text, have } }),
};
