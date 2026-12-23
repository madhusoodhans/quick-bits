import { useState } from "react";
import { ChartPie, Coins, RotateCcw, Timer } from "lucide-react";
import SegmentedControl from "../components/arc/segmented-control/segmented-control";
import { Tooltip } from "../components/arc/tooltip/tooltip";
import { configStandin, dur, usd, WHO_NAME } from "../format";
import { median, rate, summary } from "../speed";
import type { Build, Config, ReqLite, Session } from "../types";

function Donut({ parts, n }: { parts: { key: string; v: number }[]; n: number }) {
  const r = 38, c = 2 * Math.PI * r, live = parts.filter(p => p.v > 0); let at = 0;
  return (
    <svg className="donut" viewBox="0 0 100 100" role="img" aria-label={parts.map(p => `${WHO_NAME[p.key as "qwen4"]} ${p.v}`).join(", ")}>
      <circle cx="50" cy="50" r={r} className="dring" />
      {live.map(p => { const len = (p.v / n) * c, g = live.length > 1 ? 2.5 : 0, el = <circle key={p.key} cx="50" cy="50" r={r} className={`dseg w-${p.key}`} strokeDasharray={`${Math.max(1, len - g)} ${c}`} strokeDashoffset={-at} />; at += len; return el; })}
      <text x="50" y="50" className="num dn">{n}</text><text x="50" y="65" className="dl">requests</text>
    </svg>
  );
}

const Bar = ({ label, value, of, parts, empty }: { label: string; value: string; of: number; parts?: { key: string; v: number }[]; empty?: boolean }) => (
  <div className="vbar"><span className="vl">{label}</span>
    <span className="vtrack">{empty ? <i className="hatch" /> : parts!.filter(p => p.v > 0).map(p => <i key={p.key} className={`w-${p.key}`} style={{ width: `${of ? (p.v / of) * 100 : 0}%` }} />)}</span>
    <span className="vv num">{value}</span></div>
);

const HEAD = [["Requests", "How many requests each model answered"], ["First token", "Median time from sending a request to its first word, routing included"], ["Prefill", "Median time the model took to read the request"],
  ["Read tok/s", "Tokens read per second of prefill, without cached ones"], ["Write tok/s", "Tokens written per second once writing starts"], ["Overall tok/s", "Tokens written over the whole request, waiting included"]] as const;

/** Who answered, how fast, and what routing saved: for this session or for all of them since the last reset. */
export function Analysis({ build, session, config, onReset }: { build: Build | null; session: Session | null; config: Config | null; onReset: () => void }) {
  const [scope, setScope] = useState("build");
  const all = scope === "session" || !build;
  const rs: ReqLite[] = (all ? session?.requests : build!.requests)?.filter(r => r.status === "done") ?? [], s = all ? session?.savings : build!.savings;
  const by = (k: string, f: (r: ReqLite) => number) => rs.filter(r => r.model === k).reduce((a, r) => a + f(r), 0);
  const models = (f: (r: ReqLite) => number) => ["qwen4", "glimmer"].map(key => ({ key, v: by(key, f) }));
  const usdOf = (r: ReqLite) => { const p = config?.prices[r.model!]; return p ? (r.tokens_in * p.in + r.tokens_out * p.out) / 1e6 : 0; };
  const standin = configStandin(config, "glimmer");
  const d3ms = all ? session?.d3_ms ?? null : median(build!.steps.flatMap(x => x.decisions).map(d => d.ms).filter(Boolean));
  const pct = (v: number | null | undefined) => (v == null || !rs.length ? "–" : `${v >= 0 ? "−" : "+"}${Math.abs(Math.round(v))}%`);
  return (
    <section className="card analysis" aria-label="Analysis and savings">
      <header className="cardhead"><h2><ChartPie size={15} aria-hidden="true" />Analysis</h2>
        <SegmentedControl label="Show" value={all ? "session" : "build"} onValueChange={setScope} options={build ? [{ value: "build", label: "This session" }, { value: "session", label: "All sessions" }] : [{ value: "session", label: "All sessions" }]} />
        <span className="reqno num">{all ? `${session?.builds ?? 0} ${session?.builds === 1 ? "session" : "sessions"}` : ""}</span>
        {all && !!session?.builds && <Tooltip content="Count from zero again. Your sessions are kept"><button type="button" className="iconbtn" aria-label="Reset the totals" onClick={onReset}><RotateCcw size={14} aria-hidden="true" /></button></Tooltip>}
      </header>
      <div className="agrid">
        <div className="who1">
          <Donut parts={models(() => 1)} n={rs.length} />
          <table className="speed num">
            <thead><tr><th><span className="sr">Model</span></th>{HEAD.map(([h, tip]) => <th key={h}><Tooltip content={tip}><span tabIndex={0}>{h}</span></Tooltip></th>)}</tr></thead>
            <tbody>
              {(["qwen4", "glimmer"] as const).map(k => { const m = summary(rs.filter(r => r.model === k)); return (
                <tr key={k} className={`w-${k}`}><th scope="row"><i aria-hidden="true" />{WHO_NAME[k]}</th><td>{m.n}</td><td>{m.first == null ? "–" : dur(m.first)}</td><td>{m.prefill == null ? "–" : dur(m.prefill)}</td><td>{rate(m.read)}</td><td>{rate(m.write)}</td><td>{rate(m.total)}</td></tr>); })}
              <tr className="w-d3"><th scope="row"><i aria-hidden="true" />D3</th><td>{(all ? session?.d3_questions : build!.totals.d3_questions) ?? 0}</td><td>{d3ms == null ? "–" : dur(d3ms)}</td><td colSpan={4} className="faint">per answer, on the CPU</td></tr>
            </tbody>
          </table>
        </div>
        <div className="save">
          <Tooltip content="Estimate: the same tokens at list prices, against Glimmer for every request"><div className="sv" tabIndex={0}><Coins size={16} aria-hidden="true" /><b className={`num ${(s?.cost_pct ?? 0) > 0 ? "good" : ""}`}>{pct(s?.cost_pct)}</b><span>cost, est.</span></div></Tooltip>
          <Bar label="Routed" value={usd(s?.usd ?? 0)} of={s?.baseline_usd ?? 0} parts={models(usdOf)} />
          <Bar label="All Glimmer" value={usd(s?.baseline_usd ?? 0)} of={s?.baseline_usd ?? 0} parts={[{ key: "glimmer", v: s?.baseline_usd ?? 0 }]} />
        </div>
        <div className="save">
          <Tooltip content={s?.baseline_ms != null ? "Estimate from Glimmer's measured speed" : standin ? "Glimmer is not running yet, so its speed is not known" : "Appears after Glimmer's first answer"}><div className="sv" tabIndex={0}><Timer size={16} aria-hidden="true" /><b className={`num ${(s?.time_pct ?? 0) > 0 ? "good" : ""}`}>{pct(s?.time_pct)}</b><span>{s?.baseline_ms != null ? "time, est." : "needs Glimmer"}</span></div></Tooltip>
          <Bar label="Routed" value={dur(s?.ms ?? 0)} of={Math.max(s?.baseline_ms ?? 0, s?.ms ?? 0)} parts={models(r => r.ms ?? 0)} />
          <Bar label="All Glimmer" value={s?.baseline_ms != null ? dur(s.baseline_ms) : "?"} of={Math.max(s?.baseline_ms ?? 0, s?.ms ?? 0)} parts={[{ key: "glimmer", v: s?.baseline_ms ?? 0 }]} empty={s?.baseline_ms == null} />
        </div>
      </div>
    </section>
  );
}
