import { Check, CircleAlert, CircleCheck, CircleHelp, CircleStop, CircleX, Clock, LoaderCircle } from "lucide-react";
import { dur, elapsed } from "../format";
import type { Build } from "../types";

const NAME = { brief: "Plan", design: "Design", write: "Write", change: "Change", check: "Check", fix: "Fix", done: "Ready" } as const;

/** Is it working, and how did it end? Always in view above the app. */
export function StatusBar({ build, now, onChecks }: { build: Build; now: number; onChecks: () => void }) {
  const { s, round } = elapsed(build, now), steps = build.steps.filter(x => x.round === round), cur = steps[steps.length - 1];
  const running = build.status === "running", all = [...build.checks, ...build.rules];
  const passed = all.filter(c => c.status === "pass").length, unsure = all.filter(c => c.status === "unsure" || c.status === "cant_check").length, failed = all.filter(c => c.status === "fail").length;
  const base = round === 0 ? (["brief", "design", "write", "check"] as const) : steps.some(x => x.kind === "change") ? (["change", "check"] as const) : (["check"] as const);
  const stages: (keyof typeof NAME)[] = [...base, ...(steps.some(x => x.kind === "fix") ? ["fix" as const] : []), "done"];
  const took = round ? `Updated in ${dur(s * 1000)}` : `Built in ${dur(s * 1000)}`;
  const [Icon, title, note] = ({
    queued: [Clock, "Waiting", build.queue_position ? `Number ${build.queue_position} in the queue` : "Starts soon"],
    running: [LoaderCircle, round ? "Updating" : "Building", cur?.title ?? "Starting"],
    done: [unsure ? CircleHelp : CircleCheck, "Ready", `${took}, ${passed} of ${all.length} checks passed${unsure ? `, ${unsure} not sure` : ""}`],
    issues: [CircleAlert, "Ready, with problems", build.error || `${failed} of ${all.length} checks failed`],
    failed: [CircleX, "Build failed", build.error || "No working app was produced"],
    stopped: [CircleStop, "Stopped", build.version ? "Showing the last saved version" : "Nothing was saved"],
  } as const)[build.status];
  return (
    <div className={`status st-${build.status}`} role="status">
      <Icon size={18} className="sicon" aria-hidden="true" />
      <p><b>{title}</b><span className="num">{note}{running && `, ${Math.floor(s)} s`}</span></p>
      {running ? (
        <ol className="stages" aria-label="Stages">{stages.map(k => {
          const on = cur?.kind === k, past = !on && steps.some(x => x.kind === k) ;
          return <li key={k} className={on ? "on" : past ? "past" : ""} aria-current={on ? "step" : undefined}>{past ? <Check size={12} aria-hidden="true" /> : <i aria-hidden="true" />}<span>{NAME[k]}</span></li>; })}</ol>
      ) : (failed > 0 || unsure > 0) && <button type="button" className="textbtn" onClick={onChecks}>See checks</button>}
      {running && <i className="sbar" aria-hidden="true" />}
    </div>
  );
}
