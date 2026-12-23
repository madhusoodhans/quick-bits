import type { ReqLite } from "./types";

/** A request in three parts: the router decides, the model reads (prefill), the model writes. All in ms. */
export function phases(r: ReqLite) {
  if (r.ttft_ms == null || r.ms == null) return null;
  const route = Math.min(r.route_ms ?? 0, r.ttft_ms);
  return { route, prefill: r.ttft_ms - route, write: Math.max(0, r.ms - r.ttft_ms) };
}
export const median = (v: number[]) => { if (!v.length) return null; const s = [...v].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
/** Tokens read per second of prefill, not counting tokens the server still had in its cache. */
export const perSec = (tokens: number, ms: number) => (ms > 0 ? (tokens / ms) * 1000 : null);
export const rate = (v: number | null) => (v == null ? "–" : v >= 1000 ? `${(v / 1000).toFixed(1)}k` : `${Math.round(v)}`);

/** Many requests together. Rates are totals over totals, so long requests count for more than short ones. */
export function summary(rs: ReqLite[]) {
  const ps = rs.map(r => ({ r, p: phases(r) })).filter((x): x is { r: ReqLite; p: NonNullable<ReturnType<typeof phases>> } => !!x.p);
  const sum = (f: (x: (typeof ps)[number]) => number) => ps.reduce((a, x) => a + f(x), 0);
  return {
    n: rs.length, first: median(ps.map(x => x.r.ttft_ms!)), prefill: median(ps.map(x => x.p.prefill)),
    read: perSec(sum(x => x.r.tokens_in - (x.r.cached ?? 0)), sum(x => x.p.prefill)), write: perSec(sum(x => x.r.tokens_out), sum(x => x.p.write)), total: perSec(sum(x => x.r.tokens_out), sum(x => x.r.ms!)),
  };
}
