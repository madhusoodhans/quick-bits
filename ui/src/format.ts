import type { Build, Config, Step } from "./types";

export const busyStatus = (s: string | undefined) => s === "running" || s === "queued";

export function dur(ms: number | null | undefined) {
  if (ms == null || !isFinite(ms)) return "";
  if (ms < 1000) return `${Math.max(0, Math.round(ms))} ms`;
  const s = ms / 1000;
  if (s < 10) return `${s.toFixed(1)} s`;
  if (s < 60) return `${Math.round(s)} s`;
  const r = Math.round(s);
  return `${Math.floor(r / 60)} min ${r % 60} s`;
}
export function clock(s: number) {
  const r = Math.max(0, Math.floor(s));
  return `${Math.floor(r / 60)}:${String(r % 60).padStart(2, "0")}`;
}
export function usd(v: number | null | undefined) {
  if (v == null) return "";
  if (v === 0) return "$0";
  if (v < 0.0001) return "<$0.0001";
  return v < 0.1 ? `$${v.toFixed(4)}` : `$${v.toFixed(2)}`;
}
export const count = (n: number) => n.toLocaleString("en-US");
export const short = (n: number) => (n >= 10000 ? `${(n / 1000).toFixed(n >= 100000 ? 0 : 1)}k` : count(n));

export type Who = "qwen4" | "glimmer" | "d3" | "code";
export const WHO_NAME: Record<Who, string> = { qwen4: "Qwen4", glimmer: "Glimmer", d3: "D3", code: "Plain code" };

/** Which model did a step: the one that was called, else D3 when only D3 answered, else plain code. */
export function stepWho(s: Step): { who: Who; label: string; standin: string | null } {
  if (s.call) {
    const { model, name, standin } = s.call;
    return { who: model, label: standin ? `${name} (${standin} standing in)` : name, standin };
  }
  if (s.decisions.length) return { who: "d3", label: s.kind === "check" ? "D3 + code" : "D3", standin: null };
  return { who: "code", label: WHO_NAME.code, standin: null };
}
export const standinTip = (who: string, by: string) => `${who} is not running yet. ${by} answered, so the speed and cost shown are ${by}'s.`;

/** The model the settings say is standing in for `key` right now, if any. */
export const configStandin = (config: Config | null, key: string) => {
  const m = config?.models.find(x => x.key === key);
  return m && !m.live ? m.standin ?? null : null;
};

/** Seconds spent on the newest round of work: the first build, or the latest change. */
export function elapsed(b: Build, now: number) {
  const round = b.steps.reduce((m, s) => Math.max(m, s.round), 0);
  const first = round > 0 ? b.steps.find(s => s.round === round)?.started : b.started;
  if (b.status === "queued" || first == null) return { s: 0, round };
  let end = b.status === "running" ? now / 1000 : b.ended;
  if (end == null) end = b.steps.reduce((m, s) => Math.max(m, s.started + (s.ms ?? 0) / 1000), first);
  return { s: Math.max(0, end - first), round };
}
