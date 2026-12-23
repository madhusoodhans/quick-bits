import { useState, type ReactNode } from "react";
import { BookOpen, Check, ChevronRight, CircleHelp, CircleCheck, Eye, Gauge, Palette, X } from "lucide-react";
import { count, dur, stepWho, usd, WHO_NAME } from "../format";
import { OPS, score2, why } from "../ops";
import { PhaseBar } from "./Phase";
import type { Build, Config, Decision, Req, Step } from "../types";

const MARK = { pass: [Check, "Passed"], fail: [X, "Failed"], unsure: [CircleHelp, "Not sure"] } as const;

function Fold({ head, children, start, className = "" }: { head: ReactNode; children: ReactNode; start?: boolean; className?: string }) {
  const [mine, setMine] = useState<boolean | null>(null), open = mine ?? !!start;
  return <li className={className}><button type="button" className="sthead" aria-expanded={open} onClick={() => setMine(!open)}><ChevronRight size={14} className="chev" aria-hidden="true" />{head}</button>{open && <div className="stbody">{children}</div>}</li>;
}

/** How D3 got to its answer: how likely it found each one, and where the cut-offs are. */
function How({ d }: { d: Decision }) {
  const h = d.how;
  if (!h) return <p className="muted small">D3 gave this {d.p.toFixed(2)} on a scale from 0 to 1.</p>;
  let from = 0;
  return (
    <div className="how">
      {!d.question.startsWith("Does this need") && <p className="asked">{h.asked}</p>}
      <ul className="odds">{h.options.map((o, i) => (
        <li key={o.name} className={i === h.options.reduce((b, x, j) => (x.p > h.options[b].p ? j : b), 0) ? "top" : ""}>
          <span className="on">{o.name}</span><span className="otrack"><i style={{ width: `${Math.max(0.5, o.p * 100)}%` }} /></span><b className="num">{o.p < 0.01 && o.p > 0 ? "<1" : Math.round(o.p * 100)}%</b>
          {o.text && <span className="ot">{o.text.replace(/^(Yes|No)[:,] ?/, "").replace(/^./, c => c.toUpperCase())}</span>}
        </li>))}</ul>
      {h.zones.length > 0 && (
        <div className="zones" role="img" aria-label={`Score ${score2(d.p)}. ${h.zones.map(z => `${z.name} up to ${z.to}`).join(", ")}`}>
          <div className="zbar">{h.zones.map(z => { const w = z.to - from, on = d.p >= from && (d.p < z.to || z.to === 1), el = <span key={z.name} className={on ? "on" : ""} style={{ flexGrow: w, flexBasis: 0 }}>{w > 0.09 ? z.name : ""}</span>; from = z.to; return el; })}
            <i className="pin" style={{ left: `${d.p * 100}%` }} /></div>
          <p className="small muted num">Score {score2(d.p)}. {h.zones.slice(0, -1).map((z, i) => `${h.zones[i + 1].name} from ${z.to}`).join(", ")}.{h.zones.some(z => z.name === "Glimmer") && " The cut-off is low on purpose: even a small chance of hard logic is worth the stronger model."}</p>
        </div>)}
      <details><summary>What D3 read</summary><pre>{h.read}</pre></details>
    </div>
  );
}

function Design({ d }: { d: NonNullable<Build["design"]> }) {
  return (
    <div className="design">
      <div className="swatches"><Palette size={14} aria-hidden="true" />{Object.entries(d.colours).map(([k, v]) => <i key={k} style={{ background: v }} title={`${k} ${v}`} />)}<span>{d.palette}, {d.shape} corners</span></div>
      <dl><dt>Layout</dt><dd>{d.layout}</dd><dt>Focus</dt><dd>{d.focus}</dd></dl>
      <div className="cols"><div><h4>Parts</h4><ul>{d.components.map(c => <li key={c}>{c}</li>)}</ul></div><div><h4>Touches</h4><ul>{d.details.map(c => <li key={c}>{c}</li>)}</ul></div></div>
    </div>
  );
}

/** Tokens of several requests together. */
const tokens = (rs: Req[]) => rs.reduce((a, r) => ({ read: a.read + r.tokens_in, cached: a.cached + (r.cached ?? 0), wrote: a.wrote + r.tokens_out }), { read: 0, cached: 0, wrote: 0 });

function Tokens({ rs }: { rs: Req[] }) {
  const t = tokens(rs), all = t.read + t.wrote;
  if (!all) return null;
  return (
    <div className="toks">
      <dl className="num"><div className="twrote"><dt>Tokens generated</dt><dd>{count(t.wrote)}</dd></div><div><dt>Tokens read</dt><dd>{count(t.read)}</dd></div><div><dt>Read from cache</dt><dd>{count(t.cached)}</dd></div><div><dt>Total</dt><dd>{count(all)}</dd></div></dl>
    </div>
  );
}

function Guides({ s, config }: { s: Step; config: Config | null }) {
  const [open, setOpen] = useState<string | null>(null), all = config?.skills ?? {}, mine = (s.skills ?? []).filter(k => all[k]);
  if (!mine.length) return null;
  return (
    <div className="guides"><h4><BookOpen size={14} aria-hidden="true" />{s.kind === "brief" ? "Design guides picked" : "Design guides used"}</h4>
      <div className="gchips">{mine.map(k => <button type="button" key={k} aria-expanded={open === k} onClick={() => setOpen(open === k ? null : k)}>{all[k].title}</button>)}</div>
      {open && all[open] && <ul className="gtext">{all[open].text.split("\n").map(l => <li key={l}>{l.replace(/^- /, "")}</li>)}</ul>}
    </div>
  );
}

function Body({ s, build, config, cutoff, price, onShow }: { s: Step; build: Build; config: Config | null; cutoff: number; price: (r: Req) => string; onShow: (id: number) => void }) {
  const reqs = build.requests.filter(r => r.step === s.id);
  return (
    <>
      <p className="muted">{s.reason}</p>
      <Tokens rs={reqs} />
      <Guides s={s} config={config} />
      {s.kind === "design" && build.design && <Design d={build.design} />}
      {!!s.notes?.length && <ul className="notes">{s.notes.map((n, i) => { const M = n.status && MARK[n.status as keyof typeof MARK]; return <li key={i} className={n.status ?? ""}>{M ? (() => { const [I, w] = M; return <I size={14} aria-label={w} />; })() : <i aria-hidden="true" />}<span>{n.text}</span></li>; })}</ul>}
      {reqs.map(r => (
        <section key={r.id} className="streq">
          <header><span className={`who w-${r.model ?? "code"} ${r.standin ? "standin" : ""}`}>{r.model ? WHO_NAME[r.model] : "Routing"}{r.standin && ` (${r.standin} for now)`}</span><span>{OPS[r.op].name}. {why(r, cutoff)}</span>
            <button type="button" className="textbtn" onClick={() => onShow(r.id)}><Eye size={13} aria-hidden="true" />Route</button></header>
          {r.status === "done" ? <PhaseBar r={r} cost={price(r)} /> : <p className="muted small">{r.status === "routing" || r.status === "answering" ? "Working" : r.status === "failed" ? "Failed" : "Stopped"}</p>}
        </section>))}
      {s.decisions.length > 0 && <><h4><Gauge size={14} aria-hidden="true" />D3 decisions</h4>
        <ul className="decs">{s.decisions.map((d, i) => <Fold key={i} head={<><span className="dq">{d.question}</span><span className="ans">{d.answer}</span><span className="dbar" aria-hidden="true"><i style={{ width: `${d.p * 100}%` }} /></span><span className="num dp">{score2(d.p)}</span></>}><How d={d} /></Fold>)}</ul></>}
    </>
  );
}

const KIND = { brief: "brief", design: "design", write: "write", change: "change" } as const;
export function Steps({ build, config, now, onShow }: { build: Build; config: Config | null; now: number; onShow: (id: number) => void }) {
  const price = (r: Req) => { const p = r.model && config?.prices[r.model]; return p ? usd((r.tokens_in * p.in + r.tokens_out * p.out) / 1e6) : ""; };
  if (!build.steps.length) return <div className="blank"><p className="muted">Steps appear here once the build starts.</p></div>;
  return (
    <div className="steps scroll" tabIndex={0} aria-label="Steps">
      <ol>{build.steps.map((s, i) => {
        const who = stepWho(s), wrote = tokens(build.requests.filter(r => r.step === s.id)).wrote, req = build.requests.find(r => r.step === s.id);
        const op = s.kind in KIND ? OPS[KIND[s.kind as keyof typeof KIND]] : req ? OPS[req.op] : null, I = s.kind === "done" ? CircleCheck : op?.icon ?? Eye;
        return <Fold key={s.id} className={`step ${s.status} ${i > 0 && build.steps[i - 1].round !== s.round ? "newround" : ""}`} start={s.status === "running"} head={<>
          <span className={`sticon w-${who.who}`}><I size={15} aria-hidden="true" /></span><span className="stname">{s.title}</span>
          {s.decisions.length > 0 && <span className="d3n w-d3" title={`${s.decisions.length} D3 decisions`}><Gauge size={13} aria-hidden="true" />{s.decisions.length}</span>}
          <span className="num sttok">{wrote > 0 && <>{count(wrote)}<small> tokens</small></>}</span><span className="stwho">{s.call ? WHO_NAME[s.call.model] : who.label}</span><span className="num stt">{s.status === "running" ? dur(Math.max(0, now - s.started * 1000)) : s.kind === "done" ? "" : dur(s.ms)}</span></>}>
          <Body s={s} build={build} config={config} cutoff={config?.cutoff ?? 0.06} price={price} onShow={onShow} /></Fold>;
      })}</ol>
      {build.requests.some(r => r.tokens_out > 0) && <div className="stotal"><b>Whole session</b><Tokens rs={build.requests} /></div>}
    </div>
  );
}
