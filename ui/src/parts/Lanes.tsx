import { useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { ChartGantt, Radio } from "lucide-react";
import { Tooltip } from "../components/arc/tooltip/tooltip";
import { dur, WHO_NAME } from "../format";
import { OPS, score2, why } from "../ops";
import { phases } from "../speed";
import type { Build, Req } from "../types";

/** Every request of the build on a time axis, one lane per model. Waiting between follow-ups is cut out. */
export function Lanes({ build, now, cutoff, selected, pinned, onPick }: { build: Build | null; now: number; cutoff: number; selected: number | null; pinned: boolean; onPick: (id: number | null) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(560);
  useLayoutEffect(() => {
    const el = box.current; if (!el) return;
    const o = new ResizeObserver(() => setW(el.clientWidth)); o.observe(el); return () => o.disconnect();
  }, []);
  const steps = build?.steps ?? [], reqs = build?.requests ?? [];
  const end = (s: { started: number; ms: number | null }) => (s.ms == null ? now / 1000 : s.started + s.ms / 1000);
  const rounds = [...new Set(steps.map(s => s.round))].map(r => { const mine = steps.filter(s => s.round === r); return { r, from: mine[0].started, to: Math.max(...mine.map(end)) }; });
  let acc = 0;
  const parts = rounds.map(p => { const at = acc; acc += Math.max(0.1, p.to - p.from); return { ...p, at }; });
  const total = Math.max(acc, 5), gap = 10, room = Math.max(50, w - gap * Math.max(0, parts.length - 1) - 4);
  const x = (t: number, round: number) => { const i = parts.findIndex(p => p.r === round), p = parts[i]; return p ? ((p.at + Math.min(Math.max(0, t - p.from), p.to - p.from)) / total) * room + i * gap : 0; };
  const key = (e: KeyboardEvent, id: number) => {
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0, next = reqs.find(r => r.id === id + d);
    if (d && next) { e.preventDefault(); onPick(next.id); box.current?.querySelector<HTMLButtonElement>(`[data-r="${next.id}"]`)?.focus(); }
  };
  const block = (r: Req) => {
    const x0 = x(r.at, r.round), x1 = x(r.ms == null ? now / 1000 : r.at + r.ms / 1000, r.round), wide = Math.max(8, x1 - x0 - 2), I = OPS[r.op].icon, ph = phases(r);
    return (
      <Tooltip key={r.id} content={`${OPS[r.op].name}, ${dur(r.ms ?? now - r.at * 1000)}. ${why(r, cutoff)}`}>
        <button type="button" data-r={r.id} className={`block w-${r.model ?? "code"} ${r.status} ${r.standin ? "standin" : ""}`} style={{ left: x0, width: wide }} aria-pressed={selected === r.id}
          aria-label={`${OPS[r.op].name}, ${WHO_NAME[r.model ?? "code"]}`} onClick={() => onPick(r.id)} onKeyDown={e => key(e, r.id)}>{ph && r.ms ? <i className="lead" style={{ width: `${((ph.route + ph.prefill) / r.ms) * 100}%` }} aria-hidden="true" /> : null}{wide > 20 && <I size={13} aria-hidden="true" />}</button>
      </Tooltip>
    );
  };
  return (
    <section className="card lanes" aria-label="Every request over time">
      <header className="cardhead"><h2><ChartGantt size={15} aria-hidden="true" />Timeline</h2>
        {pinned && <button type="button" className="textbtn" onClick={() => onPick(null)}><Radio size={13} aria-hidden="true" />Latest</button>}
        <span className="reqno num">{build && build.totals.ms ? dur(acc * 1000) : ""}</span></header>
      <div className="lanegrid">
        {(["qwen4", "glimmer", "d3"] as const).map(k => <span key={k} className={`lname w-${k}`}><i aria-hidden="true" />{WHO_NAME[k]}</span>)}
        <div ref={box} className="lanebox">
          {["qwen4", "glimmer", "d3"].map((k, i) => <div key={k} className="lane" style={{ top: i * 28 }}>
            {k !== "d3" ? reqs.filter(r => (r.model ?? "qwen4") === k).map(block)
              : steps.flatMap(s => s.decisions.map((d, j) => {
                const t = d.at ?? s.started + ((s.ms ?? 0) / 1000) * ((j + 1) / (s.decisions.length + 1));
                return <Tooltip key={`${s.id}-${j}`} content={`${d.question} ${d.answer}, ${score2(d.p)}`}><i className="tick w-d3" style={{ left: x(t, s.round) }} tabIndex={0} role="img" aria-label={`${d.question} ${d.answer}`} /></Tooltip>;
              }))}
          </div>)}
          {parts.slice(1).map((p, i) => <i key={p.r} className="cut" style={{ left: (p.at / total) * room + i * gap + gap / 2 }} title="Follow-up" />)}
        </div>
      </div>
    </section>
  );
}
