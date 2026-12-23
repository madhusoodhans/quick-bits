import { Tooltip } from "../components/arc/tooltip/tooltip";
import { count, dur } from "../format";
import { perSec, phases, rate } from "../speed";
import type { ReqLite } from "../types";

/** Where the time of one request went, and how fast it was. */
export function PhaseBar({ r, cost }: { r: ReqLite; cost: string }) {
  const p = phases(r);
  if (!p) return null;
  const parts = [["route", "Routing", p.route], ["prefill", "Prefill", p.prefill], ["write", "Writing", p.write]] as const;
  const fresh = r.tokens_in - (r.cached ?? 0);
  const facts: [string, string, string][] = [
    ["First token", dur(r.ttft_ms), "From sending the request to the first word, routing included"],
    ["Prefill", `${rate(perSec(fresh, p.prefill))} tok/s`, `${count(r.tokens_in)} tokens in, ${count(r.cached ?? 0)} of them already cached`],
    ["Writing", `${rate(perSec(r.tokens_out, p.write))} tok/s`, `${count(r.tokens_out)} tokens written in ${dur(p.write)}`],
    ["Overall", `${rate(perSec(r.tokens_out, r.ms!))} tok/s`, "Tokens written over the whole request, waiting included"],
    ["Cost", cost, "At the list price of the model the router chose"],
  ];
  return (
    <div className={`phase w-${r.model ?? "code"}`}>
      <div className="phbar" role="img" aria-label={parts.map(([, n, v]) => `${n} ${dur(v)}`).join(", ")}>
        {parts.filter(x => x[2] > 0).map(([k, n, v]) => <Tooltip key={k} content={`${n}: ${dur(v)}`}><i className={`ph-${k}`} style={{ flexGrow: v }} tabIndex={-1} /></Tooltip>)}
      </div>
      <ul className="phkeys num">{parts.map(([k, n, v]) => <li key={k}><i className={`ph-${k}`} aria-hidden="true" />{n} {dur(v)}</li>)}<li className="phtotal">{dur(r.ms)}</li></ul>
      <dl className="phfacts num">{facts.map(([n, v, tip]) => <Tooltip key={n} content={tip}><div tabIndex={0}><dt>{n}</dt><dd>{v}</dd></div></Tooltip>)}</dl>
    </div>
  );
}
