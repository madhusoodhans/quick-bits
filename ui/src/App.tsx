import { useCallback, useEffect, useRef, useState } from "react";
import { ThemeSwitch, type Theme } from "./components/arc/theme-switch/theme-switch";
import { api, Unreachable } from "./api";
import { busyStatus, clock, elapsed, WHO_NAME } from "./format";
import { useBuild } from "./useBuild";
import { Sessions, STATUS_WORD, type Folds } from "./parts/Sessions";
import { Composer } from "./parts/Composer";
import { Hero, type Tab } from "./parts/Hero";
import { Flow } from "./parts/Flow";
import { Steps } from "./parts/Steps";
import { Lanes } from "./parts/Lanes";
import { Analysis } from "./parts/Analysis";
import { RulesBar, type LocalRule } from "./parts/Rules";
import { PanelRightClose, PanelRightOpen } from "lucide-react";
import { Tooltip } from "./components/arc/tooltip/tooltip";
import type { BuildRow, Config, Session } from "./types";
import vsrLogo from "./assets/vllm-sr-logo-white.png";
import amdLogo from "./assets/amd-logo-white.svg";

const hashId = () => { const m = /^#b=([^&]+)/.exec(location.hash); return m ? decodeURIComponent(m[1]) : null; };
function stored<T>(key: string, fallback: T): T {
  try { const v = localStorage.getItem(key); return v === null ? fallback : (JSON.parse(v) as T); } catch { return fallback; }
}
function useStored<T>(key: string, fallback: T) {
  const [v, setV] = useState<T>(() => stored(key, fallback));
  useEffect(() => { try { localStorage.setItem(key, JSON.stringify(v)); } catch { /* ignore */ } }, [key, v]);
  return [v, setV] as const;
}

export function App() {
  const [theme, setTheme] = useState<Theme>(() => (document.documentElement.dataset.theme === "dark" ? "dark" : "light"));
  const [config, setConfig] = useState<Config | null>(null);
  const [builds, setBuilds] = useState<BuildRow[]>([]);
  const [unreachable, setUnreachable] = useState(false);
  const [id, setId] = useState<string | null>(hashId);
  const [prompt, setPrompt] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [ruleError, setRuleError] = useState("");
  const [local, setLocal] = useStored<LocalRule[]>("opa.draft", []);
  const [sideOpen, setSideOpen] = useStored("opa.side", true);
  const [folds, setFolds] = useStored<Folds>("opa.folds", { simple: true, medium: false, hard: false, recent: true });
  const [session, setSession] = useState<Session | null>(null);
  const [pinned, setPinned] = useState<number | null>(null);
  const [tab, setTab] = useState<Tab>("preview");
  const [version, setVersion] = useState<number | null>(null);
  const [now, setNow] = useState(Date.now());
  const chose = useRef(false);

  const live = useBuild(id);
  const { build, files, writing, apply } = live;
  const running = busyStatus(build?.status);

  const go = useCallback((next: string | null) => {
    setId(next); setVersion(null); setTab("preview"); setError(""); setRuleError(""); chose.current = false;
    const url = location.pathname + location.search + (next ? `#b=${encodeURIComponent(next)}` : "");
    if (next !== hashId()) history.pushState(null, "", url);
  }, []);
  useEffect(() => {
    const on = () => { setId(hashId()); setVersion(null); setTab("preview"); };
    addEventListener("popstate", on); addEventListener("hashchange", on);
    return () => { removeEventListener("popstate", on); removeEventListener("hashchange", on); };
  }, []);
  useEffect(() => { if (live.missing) go(null); }, [live.missing, go]);

  // Settings and the list of builds: load, then keep the list fresh. Failures retry quietly.
  const status = build?.status;
  useEffect(() => {
    let off = false, timer = 0;
    const load = async () => {
      try {
        const [c, b] = await Promise.all([config ? Promise.resolve(config) : api.config(), api.builds()]);
        if (off) return;
        setConfig(c); setBuilds(b); setUnreachable(false);
        timer = window.setTimeout(load, 5000);
      } catch (e) {
        if (off) return;
        if (e instanceof Unreachable) setUnreachable(true);
        timer = window.setTimeout(load, 2500);
      }
    };
    void load();
    return () => { off = true; window.clearTimeout(timer); };
  }, [config, status, id]);
  // A restarted engine may have other settings: read them again after an outage.
  useEffect(() => { if (!unreachable && config) api.config().then(setConfig).catch(() => {}); }, [unreachable]); // eslint-disable-line

  // The session totals move whenever a request finishes.
  const finished = build?.requests.filter(r => r.ms != null).length ?? 0;
  useEffect(() => { let off = false; api.session().then(s => { if (!off) setSession(s); }).catch(() => {}); return () => { off = true; }; }, [finished, status, id, unreachable]);
  // New work takes over the flowchart again.
  useEffect(() => { setPinned(null); }, [id, status]);

  useEffect(() => {
    if (status !== "running") return;
    setNow(Date.now());
    const t = window.setInterval(() => setNow(Date.now()), 100);
    return () => window.clearInterval(t);
  }, [status]);

  // Follow the work: code while it is written, the preview when a version arrives, unless a tab was chosen by hand.
  useEffect(() => { if (status === "running") chose.current = false; }, [status, build?.id]);
  const hasCode = running && !!writing && (build?.version ?? 0) > 0;
  const current = build?.steps[build.steps.length - 1];
  useEffect(() => {
    if (hasCode && !chose.current && current?.status === "running" && (current.kind === "fix" || current.kind === "change" || current.kind === "write")) setTab("code");
  }, [hasCode, current?.id, current?.status, current?.kind, files]);
  const seen = useRef<{ id: string; v: number } | null>(null);
  useEffect(() => {
    if (!build) return;
    const prev = seen.current;
    seen.current = { id: build.id, v: build.version };
    if (prev && prev.id === build.id && build.version > prev.v) { setVersion(null); if (!chose.current) setTab("preview"); }
  }, [build]);

  const start = async () => {
    setSending(true); setError("");
    try {
      const b = await api.create(prompt.trim(), local.map(r => r.text));
      setLocal([]); setPrompt("");
      go(b.id);
    } catch (e) {
      if (e instanceof Unreachable) setUnreachable(true);
      setError((e as Error).message);
    } finally { setSending(false); }
  };
  const stop = async () => { if (id) try { apply(await api.stop(id)); } catch (e) { setError((e as Error).message); } };
  /** Rules belong to their session, so a new one starts without any. Picking an example while drafting keeps the draft's rules. */
  const fresh = (text = "") => { if (id || !text) setLocal([]); setPrompt(text); go(null); };

  /** Adds a rule to the open session, or to the draft. Returns what is wrong with it, or null. */
  const addRule = async (text: string) => {
    setRuleError("");
    try {
      if (id) apply(await api.addRule(id, text));
      else { const ok = await api.checkRule(text, local.map(r => r.text)); setLocal(l => [...l, { id: `d${Date.now()}`, ...ok }]); }
      return null;
    } catch (e) { return (e as Error).message; }
  };
  const removeRule = async (rid: string) => {
    setRuleError("");
    if (!id) { setLocal(l => l.filter(r => r.id !== rid)); return; }
    try { apply(await api.removeRule(id, rid)); } catch (e) { setRuleError((e as Error).message); }
  };

  useEffect(() => { document.title = build ? `${running ? "Building" : STATUS_WORD[build.status]}: ${build.title || build.prompt}` : "Quick Bits"; }, [running, build?.status, build?.title, build?.prompt]); // eslint-disable-line

  const time = build ? elapsed(build, now) : null;
  const limit = build?.limit_s ?? config?.limit_s ?? 600;
  const lost = unreachable || (live.lost && !live.missing);
  const reqs = build?.requests ?? [];
  const latest = reqs[reqs.length - 1] ?? null;
  const shown = reqs.find(r => r.id === pinned) ?? latest;
  const waiting = latest?.status === "routing" || latest?.status === "answering";
  const judging = pinned == null && current?.kind === "check" && current.status === "running" && !waiting;
  const step = current && running ? `${current.title}. ${current.reason}` : "";

  const rules = <RulesBar build={build} local={local} onAdd={addRule} onRemove={rid => void removeRule(rid)} error={ruleError} />;

  return (
    <div className="app">
      <header className="hdr">
        <div className="hdr-brand"><img className="vsr" src={vsrLogo} alt="vLLM Semantic Router" />
          {lost && <p className="offline" role="status"><i className="pulse" aria-hidden="true" />Can't reach the engine. Retrying.</p>}
        </div>
        <div className="hdr-title"><h1>Quick Bits</h1><p>One prompt, one iPhone app</p></div>
        <div className="hdr-actions">
          <div className="timer num" role="timer" aria-label="Build time">
            <span className="tl">{time?.round ? "Change time" : "Build time"}</span>
            <span className="tv">{clock(time?.s ?? 0)}</span>
            <span className="tl">of {clock(limit)}</span>
          </div>
          <ThemeSwitch theme={theme} iconOnly variant="rise" onThemeChange={next => {
            document.documentElement.dataset.theme = next; setTheme(next);
            try { localStorage.setItem("theme", next); } catch { /* ignore */ }
          }} />
          <img className="amd" src={amdLogo} alt="AMD" />
        </div>
      </header>
      <p className="sr" role="status">{build ? `${STATUS_WORD[build.status]}. ${step}` : ""}</p>
      <main className={`main ${sideOpen ? "" : "wideapp"}`}>
        <Sessions config={config} builds={builds} current={id} prompt={prompt} folds={folds} setFolds={setFolds} onNew={() => fresh()} onExample={fresh} onPick={go} />
        {build ? (
          <Hero key={build.id} build={build} files={files} writing={writing} tab={tab} onTab={t => { chose.current = true; setTab(t); }}
            version={version} onVersion={setVersion} onChanged={apply} onStop={() => void stop()} rules={rules}
            now={now} steps={<Steps build={build} config={config} now={now} onShow={r => { setPinned(r); setSideOpen(true); }} />} />
        ) : id ? <section className="card hero" aria-label="Your app"><div className="blank"><p className="muted">Loading</p></div></section>
          : <Composer prompt={prompt} setPrompt={setPrompt} ready={!!config} sending={sending} error={error} onBuild={() => void start()} rules={rules} />}
        {sideOpen ? (
          <aside className="middle" id="side" aria-label="Routing and analysis">
            <Flow build={build} config={config} now={now} req={shown} total={reqs.length} live={pinned == null && running} judging={judging}
              fold={<Tooltip content="Hide routing"><button type="button" className="iconbtn" aria-label="Hide routing and analysis" aria-expanded="true" onClick={() => setSideOpen(false)}><PanelRightClose size={16} aria-hidden="true" /></button></Tooltip>} />
            <Lanes build={build} now={now} cutoff={config?.cutoff ?? 0.06} selected={judging ? null : shown?.id ?? null} pinned={pinned != null} onPick={setPinned} />
            <Analysis build={build} session={session} config={config} onReset={() => void api.newSession().then(setSession).catch(() => {})} />
          </aside>
        ) : (
          <aside className="card rail" aria-label="Routing and analysis, hidden">
            <button type="button" className="iconbtn" aria-label="Show routing and analysis" aria-expanded="false" onClick={() => setSideOpen(true)}><PanelRightOpen size={16} aria-hidden="true" /></button>
            <span className="railtext">Routing</span>
            {(["qwen4", "glimmer", "d3"] as const).map(k => { const on = running && (judging ? k === "d3" : waiting && latest?.model === k), n = k === "d3" ? build?.totals.d3_questions ?? 0 : reqs.filter(r => r.model === k).length;
              return <Tooltip key={k} side="left" content={`${WHO_NAME[k]}: ${n} ${k === "d3" ? "answers" : "requests"}`}><span className={`railm num w-${k} ${on ? "on" : ""}`} tabIndex={0}>{n}</span></Tooltip>; })}
          </aside>
        )}
      </main>
    </div>
  );
}
