import { useState, type FormEvent } from "react";
import { Check, CircleDashed, CircleHelp, EyeOff, Plus, ShieldCheck, X } from "lucide-react";
import { Button } from "../components/arc/button/button";
import { Dialog, DialogContent } from "../components/arc/dialog/dialog";
import { Input } from "../components/arc/input/input";
import { Tooltip } from "../components/arc/tooltip/tooltip";
import { busyStatus } from "../format";
import type { Build } from "../types";

const SUGGESTED = ["No blue anywhere", "Must have a reset button", "Friendly tone", "No emojis"];
/** A rule of a session that has not started. It has already been validated. */
export interface LocalRule { id: string; text: string; how: string }
const LOOK = { pass: [Check, "Followed"], fail: [X, "Broken"], unsure: [CircleHelp, "Not sure"], cant_check: [EyeOff, "Can't be checked"], pending: [CircleDashed, "Not checked yet"] } as const;

/** Type a rule, D3 decides if it is one, and only then is it added. */
function AddRule({ open, onOpenChange, onAdd, have, started }: { open: boolean; onOpenChange: (o: boolean) => void; onAdd: (t: string) => Promise<string | null>; have: string[]; started: boolean }) {
  const [text, setText] = useState(""), [error, setError] = useState(""), [checking, setChecking] = useState(false);
  const change = (o: boolean) => { if (checking) return; onOpenChange(o); if (o) { setText(""); setError(""); } };
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (checking) return;
    if (!text.trim()) { setError("Type a rule first."); return; }
    setChecking(true); setError("");
    const wrong = await onAdd(text.trim());
    setChecking(false);
    if (wrong) setError(wrong); else { onOpenChange(false); setText(""); }
  };
  return (
    <Dialog open={open} onOpenChange={change}>
      <DialogContent title="Add a rule" description={started ? "The app is checked against it now, and fixed if it breaks it." : "The app is checked against it, and fixed if it breaks it."}>
        <form className="ruleform" onSubmit={submit} noValidate>
          <Input label="Rule" value={text} maxLength={200} autoFocus autoComplete="off" placeholder="No blue anywhere" error={error || undefined} onChange={e => { setText(e.target.value); setError(""); }} />
          <div className="ideas" role="group" aria-label="Ideas">
            {SUGGESTED.filter(s => !have.includes(s)).map(s => <button key={s} type="button" className="idea" onClick={() => { setText(s); setError(""); }}>{s}</button>)}
          </div>
          <div className="formend">
            <Button type="button" variant="secondary" size="sm" disabled={checking} onClick={() => change(false)}>Cancel</Button>
            <Button type="submit" size="sm" loading={checking}>{checking ? "Checking" : "Add rule"}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** The rules of one session, always in view above its app. */
export function RulesBar({ build, local, onAdd, onRemove, error }: { build: Build | null; local: LocalRule[]; onAdd: (t: string) => Promise<string | null>; onRemove: (id: string) => void; error: string }) {
  const [open, setOpen] = useState(false);
  const rows = build ? build.rules.map(r => ({ ...r, note: r.evidence })) : local.map(r => ({ id: r.id, text: r.text, status: "pending" as const, fixed: false, note: r.how }));
  const busy = busyStatus(build?.status);
  return (
    <div className="rulesbar" role="group" aria-label="Rules">
      <span className="rtitle"><ShieldCheck size={15} aria-hidden="true" />Rules</span>
      <ul aria-live="polite">
        {rows.map(r => { const [I, word] = LOOK[r.status]; return (
          <li key={r.id} className={`rchip ${r.status} ${busy && r.status === "pending" ? "busy" : ""}`}>
            <Tooltip side="bottom" content={`${r.status === "pass" && r.fixed ? "Was broken, now fixed" : word}${r.note ? `. ${r.note.slice(0, 220)}` : ""}`}><span className="rmain" tabIndex={0}><I size={14} aria-label={word} /><span>{r.text}</span></span></Tooltip>
            <button type="button" className="x" aria-label={`Remove rule: ${r.text}`} onClick={() => onRemove(r.id)}><X size={13} aria-hidden="true" /></button>
          </li>); })}
        <li><button type="button" className="rchip add" onClick={() => setOpen(true)}><Plus size={14} aria-hidden="true" />Add rule</button></li>
      </ul>
      {error && <p className="err" role="alert">{error}</p>}
      <AddRule open={open} onOpenChange={setOpen} onAdd={onAdd} have={rows.map(r => r.text)} started={!!build?.version} />
    </div>
  );
}
