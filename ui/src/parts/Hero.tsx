import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Check as CheckIcon, ChevronLeft, ChevronRight, CircleDashed, Code2, Eye, Footprints, HelpCircle, ListChecks, Monitor, Smartphone, Square, X } from "lucide-react";
import { LoaderCircle } from "lucide-react";
import { Badge } from "../components/arc/badge/badge";
import { Button } from "../components/arc/button/button";
import { Input } from "../components/arc/input/input";
import { Tooltip } from "../components/arc/tooltip/tooltip";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/arc/tabs/tabs";
import { api } from "../api";
import { busyStatus, stepWho } from "../format";
import type { Build, Check, Files } from "../types";
import { Phone } from "./Phone";
import { StatusBar } from "./Progress";

export type Tab = "preview" | "code" | "checks" | "steps";
const ORDER = ["index.html", "styles.css", "app.js"];
const names = (f: Files) => Object.keys(f).sort((a, b) => (ORDER.indexOf(a) + 1 || 9) - (ORDER.indexOf(b) + 1 || 9) || a.localeCompare(b));

/** Code as plain text. Follows the bottom while text arrives, unless the reader has scrolled up. */
export function CodeView({ text, follow, label }: { text: string; follow: boolean; label: string }) {
  const ref = useRef<HTMLPreElement>(null);
  const stick = useRef(true);
  useEffect(() => { stick.current = true; if (ref.current) ref.current.scrollTop = 0; }, [label]);
  useEffect(() => { if (follow) stick.current = true; }, [follow]);
  // Runs after every render: a hidden tab has no height, so this also catches up when it is shown.
  useLayoutEffect(() => { const el = ref.current; if (el && follow && stick.current) el.scrollTop = el.scrollHeight; });
  return (
    <pre ref={ref} className="code scroll" tabIndex={0} aria-label={label}
      onScroll={e => { const el = e.currentTarget; if (el.clientHeight) stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40; }}>{text}</pre>
  );
}

function Progress({ build, files, writing }: { build: Build; files: Files; writing: string | null }) {
  const step = [...build.steps].reverse().find(s => s.status === "running") ?? build.steps[build.steps.length - 1];
  const who = step ? stepWho(step) : null;
  const text = writing ? files[writing] ?? "" : "";
  if (build.status === "queued") return (
    <div className="blank">
      <p className="big">Waiting to start</p>
      <p className="muted">{build.queue_position ? `Position ${build.queue_position} in the queue. ` : ""}One build runs at a time.</p>
    </div>
  );
  if (!busyStatus(build.status)) return (
    <div className="blank">
      <p className="big">No app to show</p>
      <p className="muted">{build.status === "stopped" ? "The build was stopped before the first version." : build.error || "This build did not produce a working app."}</p>
    </div>
  );
  return (
    <div className="progress">
      <div className="progresshead">
        <p className="big">{step?.title ?? "Starting"}{who && <span className={`who w-${who.who} ${who.standin ? "standin" : ""}`}>{who.label}</span>}</p>
        {build.brief && !text && (
          <div className="brief">
            <p><span className="name">{build.brief.name}.</span> {build.brief.summary}</p>
            <ul>{build.brief.features.map((f, i) => <li key={i}>{f}</li>)}</ul>
          </div>
        )}
      </div>
      {text ? (
        <div className="livecode">
          <p className="faint small">Writing {writing}</p>
          <CodeView text={text} follow label={`Live code, ${writing}`} />
        </div>
      ) : <div className="skeletonish" aria-hidden="true"><i /><i /><i /><i /></div>}
    </div>
  );
}

const CHECK_WORD = { pending: "Waiting", pass: "Passed", fail: "Failed", unsure: "Not sure" } as const;
function CheckIconFor({ c }: { c: Check }) {
  const p = { size: 15, "aria-hidden": true as const };
  return <span className={`ci ${c.status}`}>{c.status === "pass" ? <CheckIcon {...p} /> : c.status === "fail" ? <X {...p} /> : c.status === "unsure" ? <HelpCircle {...p} /> : <CircleDashed {...p} />}</span>;
}
function Checks({ checks }: { checks: Check[] }) {
  if (!checks.length) return <div className="blank"><p className="muted">Checks appear here once the first version is written.</p></div>;
  return (
    <div className="checks scroll" tabIndex={0} aria-label="Checks">
      {([["does", "Does what you asked"], ["works", "Works properly"]] as const).map(([g, title]) => {
        const list = checks.filter(c => c.group === g);
        return list.length ? (
          <section key={g}>
            <h3>{title}</h3>
            <ul>{list.map(c => (
              <li key={c.id}>
                <CheckIconFor c={c} />
                <div className="ct"><p>{c.text}</p>{c.evidence && <p className="muted small">{c.evidence}</p>}</div>
                <span className="by faint small">{c.by === "d3" ? "Judged by D3" : "Measured by code"}</span>
                <Badge size="sm" tone={c.status === "pass" ? "success" : c.status === "fail" ? "danger" : c.status === "unsure" ? "warning" : "neutral"}>{c.fixed && c.status === "pass" ? "Fixed" : CHECK_WORD[c.status]}</Badge>
              </li>
            ))}</ul>
          </section>
        ) : null;
      })}
    </div>
  );
}

/** Lies over an app that is not finished, so nobody taps or types into it. */
function Veil({ build }: { build: Build }) {
  const step = build.steps[build.steps.length - 1], again = (step?.round ?? 0) > 0;
  return (
    <div className="veil"><div role="status"><LoaderCircle size={34} className="spin" aria-hidden="true" />
      <b>{build.status === "queued" ? "Waiting to start" : again ? "Updating your app" : "Almost ready"}</b>
      <span>{build.status === "running" && step ? `${step.title}. ` : ""}You can use it when this is done.</span></div></div>
  );
}

export function Hero({ build, files, writing, tab, onTab, version, onVersion, onChanged, onStop, rules, steps, now }: {
  build: Build; files: Files; writing: string | null; tab: Tab; onTab: (t: Tab) => void;
  version: number | null; onVersion: (v: number | null) => void; onChanged: (b: Build) => void; onStop: () => void; rules: ReactNode; steps: ReactNode; now: number;
}) {
  const [width, setWidth] = useState(() => { try { return localStorage.getItem("view") === "wide" ? "wide" : "phone"; } catch { return "phone"; } });
  const view = (w: string) => { setWidth(w); try { localStorage.setItem("view", w); } catch { /* ignore */ } };
  const [file, setFile] = useState<string | null>(null);
  const [old, setOld] = useState<{ v: number; files: Files } | null>(null);
  const [change, setChange] = useState("");
  const [err, setErr] = useState("");
  const [sending, setSending] = useState(false);
  const running = busyStatus(build.status);
  const shown = version ?? build.version;
  const past = version != null && version !== build.version;

  useEffect(() => {
    if (!past) return;
    let off = false;
    api.files(build.id, shown).then(f => { if (!off) setOld({ v: shown, files: f }); }).catch(() => {});
    return () => { off = true; };
  }, [past, shown, build.id]);
  // While text arrives, follow the file being written.
  useEffect(() => { if (running && writing) setFile(null); }, [writing, running]);

  const codeFiles = past ? (old?.v === shown ? old.files : {}) : files;
  const list = names(codeFiles);
  const open = file && list.includes(file) ? file : !past && writing && list.includes(writing) ? writing : list[0];
  const failing = build.checks.filter(c => c.status === "fail" || (build.status === "issues" && c.status === "unsure")).length;
  const unsure = build.checks.filter(c => c.status === "unsure").length;
  const veil = running && !past && <Veil build={build} />;      // an older version is finished, so it stays usable
  const note = build.versions.find(v => v.n === shown)?.note;

  const pick = (v: number) => onVersion(v === build.version ? null : v);
  const send = async (e: FormEvent) => {
    e.preventDefault();
    const text = change.trim();
    if (!text || sending) return;
    setSending(true); setErr("");
    try { onChanged(await api.change(build.id, text)); setChange(""); }
    catch (x) { setErr((x as Error).message); }
    finally { setSending(false); }
  };

  return (
    <section className={`card hero ${tab === "preview" && width === "phone" ? "phoneview" : ""}`} aria-label="Your app">
      <Tabs value={tab} onValueChange={v => onTab(v as Tab)} className="herotabs">
        <div className="herobar">
          <TabsList aria-label="View">
            <TabsTrigger value="preview"><Eye className="ti" size={14} aria-hidden="true" />App</TabsTrigger>
            <TabsTrigger value="code"><Code2 className="ti" size={14} aria-hidden="true" />Code</TabsTrigger>
            <TabsTrigger value="checks"><ListChecks className="ti" size={14} aria-hidden="true" />Checks{failing ? <span className="count bad num">{failing}<span className="sr"> not passed</span></span> : unsure ? <span className="count warn num">{unsure}<span className="sr"> not sure</span></span> : null}</TabsTrigger>
            <TabsTrigger value="steps"><Footprints className="ti" size={14} aria-hidden="true" />Steps</TabsTrigger>
          </TabsList>
          <div className="herotitle" title={build.prompt}>
            <h2>{build.title || build.prompt}</h2>
          </div>
          <div className="herotools">
            {running && <Button type="button" variant="secondary" size="sm" onClick={onStop}><Square size={12} aria-hidden="true" />Stop</Button>}
            {build.versions.length > 1 && (tab === "preview" || tab === "code") && (
              <div className="vpick" role="group" aria-label="Version">
                <button type="button" className="iconbtn" aria-label="Older version" disabled={shown <= 1} onClick={() => pick(shown - 1)}><ChevronLeft size={15} aria-hidden="true" /></button>
                <span className="num" aria-live="polite">v{shown} of {build.version}</span>
                <button type="button" className="iconbtn" aria-label="Newer version" disabled={shown >= build.version} onClick={() => pick(shown + 1)}><ChevronRight size={15} aria-hidden="true" /></button>
              </div>
            )}
            {tab === "preview" && (
              <Tooltip content={width === "phone" ? "Show as a wide page" : "Show on an iPhone"}><button type="button" className="iconbtn" aria-label={width === "phone" ? "Show as a wide page" : "Show on an iPhone"} onClick={() => view(width === "phone" ? "wide" : "phone")}>{width === "phone" ? <Monitor size={16} aria-hidden="true" /> : <Smartphone size={16} aria-hidden="true" />}</button></Tooltip>
            )}
          </div>
        </div>
        <StatusBar build={build} now={now} onChecks={() => onTab("checks")} />
        {rules}
        {width === "phone" && tab === "preview" && build.versions.length > 1 && note && <p className="faint small pnote">Version {shown}: {note}</p>}
        <div className="heropanels">
          <TabsContent value="preview" forceMount className="panel">
            {width === "phone" ? (build.version > 0 ? (
              <Phone key={`${build.id}/${shown}`} src={`/apps/${encodeURIComponent(build.id)}/${shown}/?device=iphone`} title={`Version ${shown} on an iPhone`} colour={build.design?.colours.background} veil={veil || undefined} />
            ) : <Phone title=""><Progress build={build} files={files} writing={writing} /></Phone>) : build.version > 0 ? (
              <>
                <div className="frame">
                  <iframe key={`${build.id}/${shown}`} src={`/apps/${encodeURIComponent(build.id)}/${shown}/`} sandbox="allow-scripts allow-forms allow-modals" title={`Preview of version ${shown}`} inert={!!veil} />{veil}
                </div>
                {(build.versions.length > 1 && note) && <p className="faint small vnote">Version {shown}: {note}</p>}
              </>
            ) : <Progress build={build} files={files} writing={writing} />}
          </TabsContent>
          <TabsContent value="code" forceMount className="panel">
            {list.length ? (
              <>
                <div className="filetabs" role="group" aria-label="Files">
                  {list.map(n => <button key={n} type="button" aria-pressed={n === open} onClick={() => setFile(n)}>{n}{running && !past && n === writing && <i className="pulse" aria-label="being written" />}</button>)}
                </div>
                <CodeView text={codeFiles[open!] ?? ""} follow={running && !past} label={`Code, ${open}`} />
              </>
            ) : <div className="blank"><p className="muted">No code yet.</p></div>}
          </TabsContent>
          <TabsContent value="steps" forceMount className="panel">{steps}</TabsContent>
          <TabsContent value="checks" forceMount className="panel"><Checks checks={build.checks} /></TabsContent>
        </div>
      </Tabs>
      {!running && build.version > 0 && (
        <form className="changebar" onSubmit={send}>
          <Input label="Ask for a change" value={change} onChange={e => setChange(e.target.value)} placeholder="Ask for a change" autoComplete="off" />
          <Button type="submit" variant="secondary" size="sm" loading={sending} disabled={!change.trim()}>Change</Button>
          {err && <p className="err" role="alert">{err}</p>}
        </form>
      )}
    </section>
  );
}
