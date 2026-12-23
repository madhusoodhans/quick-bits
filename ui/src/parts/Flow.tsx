import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Bot, Brain, Bug, CircleHelp, Eye, FileCode2, Gauge, RotateCcw, Route as RouteIcon, Sparkles, Split, Type, type LucideIcon } from "lucide-react";
import { Tooltip } from "../components/arc/tooltip/tooltip";
import { configStandin, dur, usd } from "../format";
import { PhaseBar } from "./Phase";
import { OPS, score2, why, type Row } from "../ops";
import type { Build, Config, Req } from "../types";

const ROWS: { key: Row; name: string; icon: LucideIcon; to: "qwen4" | "glimmer" | "d3"; think?: boolean; tip: string }[] = [
  { key: "small", name: "Small job", icon: Sparkles, to: "qwen4", tip: "Plans, test plans, and fixes to looks or wording go to Qwen4" },
  { key: "code", name: "New code", icon: FileCode2, to: "qwen4", tip: "D3 reads the request and scores how much programming logic it needs" },
  { key: "fix", name: "Bug", icon: Bug, to: "glimmer", tip: "Something in the app does not work: Glimmer fixes it" },
  { key: "hard", name: "Retry", icon: RotateCcw, to: "glimmer", think: true, tip: "A fix failed, or you said the last change is not right: Glimmer thinks harder" },
  { key: "doubt", name: "In doubt", icon: CircleHelp, to: "glimmer", think: true, tip: "The app and its test disagree: Glimmer thinks it through" },
  { key: "judge", name: "App check", icon: Eye, to: "d3", tip: "The app runs in a hidden browser, and D3 judges what was seen and your rules" },
];

/** D3's score on a log scale, because simple requests sit near 0.01 and hard ones near 1. */
const at = (p: number) => Math.min(1, Math.max(0, (Math.log10(Math.max(p, 0.001)) + 3) / 3));
const arc = (r: number, a: number, b: number) => {
  const pt = (t: number) => `${r + 4 - r * Math.cos(Math.PI * t)} ${r + 4 - r * Math.sin(Math.PI * t)}`;
  return `M${pt(a)} A${r} ${r} 0 0 1 ${pt(b)}`;
};
function Dial({ score, cutoff, asking }: { score: number | null; cutoff: number; asking: boolean }) {
  const r = 30, c = at(cutoff), ang = score == null ? 0 : at(score) * 180;
  return (
    <svg className={`dial ${asking ? "asking" : ""}`} width={2 * r + 8} height={r + 8} aria-hidden="true">
      <path d={arc(r, 0, c - 0.02)} className="dlow" /><path d={arc(r, c + 0.02, 1)} className="dhigh" />
      <line x1={r + 4} y1={r + 4} x2={9} y2={r + 4} className="needle" style={{ transform: `rotate(${ang}deg)`, transformOrigin: `${r + 4}px ${r + 4}px`, opacity: score == null && !asking ? 0.25 : 1 }} />
      <circle cx={r + 4} cy={r + 4} r={3} className="hubdot" />
    </svg>
  );
}

const curve = (x1: number, y1: number, x2: number, y2: number) => { const m = (x1 + x2) / 2; return `M${x1} ${y1} C${m} ${y1} ${m} ${y2} ${x2} ${y2}`; };

export function Flow({ build, config, now, req, total, live, judging, fold }: { build: Build | null; config: Config | null; now: number; req: Req | null; total: number; live: boolean; judging: boolean; fold: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [{ w, h }, setSize] = useState({ w: 640, h: 360 });
  useLayoutEffect(() => {
    const el = box.current; if (!el) return;
    const o = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    o.observe(el); return () => o.disconnect();
  }, []);
  const price = (r: Req) => { const p = r.model && config?.prices[r.model]; return p ? (r.tokens_in * p.in + r.tokens_out * p.out) / 1e6 : 0; };
  const cutoff = config?.cutoff ?? 0.06;
  const all = build?.requests ?? [];
  const row: Row | null = judging ? "judge" : req ? OPS[req.op].row : null;
  const busy = judging || req?.status === "routing" || req?.status === "answering";
  const model = judging ? "d3" : req?.model ?? null;
  const op = req ? OPS[req.op] : null;
  const isCode = row === "code", score = isCode ? req!.score : null;

  // Columns and rows, from the size of the panel.
  const small = w < 600;
  const nodeW = small ? 104 : 124, reqW = small ? 80 : 108, pillW = 122, gateW = small ? 84 : 92;
  const rowY = (i: number) => 24 + (i * (h - 48)) / (ROWS.length - 1);
  const xReq = 12, xHub = xReq + reqW + (small ? 22 : 34), xPill = xHub + (small ? 30 : 46), xNode = w - nodeW - 12;
  const pillEnd = xPill + pillW, xGate = Math.round((pillEnd + xNode - gateW) / 2);
  const cy = h / 2, gateY = rowY(1) + 10;
  const my = { qwen4: rowY(0) + 10, glimmer: rowY(3), d3: rowY(5) - 8 };
  const counts = Object.fromEntries(ROWS.map(r => [r.key, all.filter(x => OPS[x.op].row === r.key).length])) as Record<Row, number>;
  counts.judge = build?.steps.reduce((n, s) => n + s.decisions.filter(d => !d.question.startsWith("Does this need") && !d.question.startsWith("Is the last change")).length, 0) ?? 0;

  type Edge = { id: string; d: string; on: boolean; m: string; delay: number };
  const edges: Edge[] = [{ id: "in", d: `M${xReq + reqW} ${cy} L${xHub - 15} ${cy}`, on: !!row, m: "code", delay: 0 }];
  ROWS.forEach((r, i) => {
    const on = row === r.key, y = r.key === "code" ? gateY : rowY(i);
    edges.push({ id: `a-${r.key}`, d: curve(xHub + 15, cy, xPill, y), on, m: model ?? "code", delay: 0.12 });
    if (r.key !== "code") edges.push({ id: `b-${r.key}`, d: curve(pillEnd, y, xNode, my[r.to]), on: on && !!model, m: r.to, delay: 0.3 });
  });
  edges.push({ id: "gate", d: `M${pillEnd} ${gateY} L${xGate} ${gateY}`, on: isCode, m: "d3", delay: 0.25 });
  edges.push({ id: "yes", d: curve(xGate + gateW, gateY + 8, xNode, my.glimmer - 14), on: isCode && model === "glimmer", m: "glimmer", delay: 0.5 });
  edges.push({ id: "no", d: curve(xGate + gateW, gateY - 8, xNode, my.qwen4 + 8), on: isCode && model === "qwen4", m: "qwen4", delay: 0.5 });
  const key = judging ? `j${build?.steps.length}` : `${build?.id}-${req?.id}`;

  return (
    <section className="card flow" aria-label="Live routing">
      <header className="cardhead">
        <h2><RouteIcon size={15} aria-hidden="true" />Routing</h2>
        {live && busy && <span className="livetag"><i className="pulse" aria-hidden="true" />Live</span>}
        <p className="whyline" aria-live="polite">
          {judging ? "D3 judges what the browser saw" : req ? why(req, cutoff) : "Each request lights up its path here"}
        </p>
        {req && !judging && <span className="reqno num">{req.id} / {total}</span>}
        {fold}
      </header>
      <div ref={box} className={`flowbox ${row ? "" : "idle"}`}>
        <svg width={w} height={h} className="wires" aria-hidden="true">
          {edges.filter(e => !e.on).map(e => <path key={e.id} d={e.d} className="wire" />)}
          {edges.filter(e => e.on).map(e => (
            <g key={`${e.id}-${key}`} className={`w-${e.m}`}>
              <path d={e.d} pathLength={1} className="wire on" style={{ animationDelay: `${e.delay}s` }} />
              {busy && <path d={e.d} className="wire flowing" style={{ animationDelay: `${e.delay + 0.3}s, 0s` }} />}
            </g>
          ))}
        </svg>
        <div className={`fnode freq ${row ? "on" : ""}`} style={{ left: xReq, top: cy, width: reqW }} key={`r${key}`}>
          {judging ? <Eye size={20} aria-hidden="true" /> : op ? <op.icon size={20} aria-hidden="true" /> : <Type size={20} aria-hidden="true" />}
          <span>{judging ? "Check the app" : op ? op.name : "Request"}</span>
        </div>
        <Tooltip content="vLLM Semantic Router reads what the request is for and picks a route"><div className={`fhub ${row ? "on" : ""} ${req?.status === "routing" && !judging ? "busy" : ""}`} style={{ left: xHub, top: cy }} tabIndex={0} role="img" aria-label="Router"><Split size={15} aria-hidden="true" /></div></Tooltip>
        {ROWS.map((r, i) => (
          <Tooltip key={r.key} content={r.tip}>
            <div className={`fpill ${row === r.key ? `on w-${model ?? "code"}` : ""}`} style={{ left: xPill, top: r.key === "code" ? gateY : rowY(i), width: pillW }} tabIndex={0}>
              <r.icon size={14} aria-hidden="true" /><span>{r.name}</span>{r.think && <Brain size={13} className="think" aria-label="with thinking" />}{counts[r.key] > 0 && <b className="num">{counts[r.key]}</b>}
            </div>
          </Tooltip>
        ))}
        <Tooltip content={`D3 asks: does this need complex programming logic? ${cutoff} or more goes to Glimmer`}>
          <div className={`fgate w-d3 ${isCode ? "on" : ""}`} style={{ left: xGate, top: gateY, width: gateW }} tabIndex={0}>
            <Dial score={score} cutoff={cutoff} asking={isCode && req!.status === "routing"} />
            <span className="num">{score != null ? score2(score) : "D3"}</span>
          </div>
        </Tooltip>
        {(["qwen4", "glimmer", "d3"] as const).map(k => {
          const m = config?.models.find(x => x.key === k), by = configStandin(config, k), on = model === k;
          const mine = all.filter(x => x.model === k && x.status === "done");
          const ms = on && !judging && req ? (req.status === "answering" ? now - req.at * 1000 : req.ms) : null;
          return (
            <Tooltip key={k} content={by ? `${m?.role}. Not running yet: ${by} answers for it` : m?.role ?? ""}>
              <div className={`fnode fmodel w-${k} ${on ? "on" : ""} ${on && busy ? "busy" : ""} ${by ? "standin" : ""}`} style={{ left: xNode, top: my[k], width: nodeW }} tabIndex={0}>
                <span className="mname">{k === "d3" ? <Gauge size={15} aria-hidden="true" /> : <Bot size={15} aria-hidden="true" />}{m?.name ?? k}</span>
                <span className="msub num">{ms != null ? dur(ms) : k === "d3" ? `${build?.totals.d3_questions ?? 0} ${build?.totals.d3_questions === 1 ? "answer" : "answers"}` : `${mine.length} done`}{by && <em>{by} for now</em>}</span>
              </div>
            </Tooltip>
          );
        })}
      </div>
      <footer className="flowfoot">
        {req && !judging && (req.status === "done" ? <PhaseBar r={req} cost={usd(price(req))} />
          : req.status === "failed" || req.status === "stopped" ? <span className="bad">{req.status === "failed" ? "Failed" : "Stopped"}</span>
            : <span className="num muted">{req.status === "routing" ? "Routing" : `Routed in ${dur(req.route_ms)}`}</span>)}
      </footer>
    </section>
  );
}
