import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { Build, Files } from "./types";

export interface Live {
  build: Build | null;
  files: Files;
  /** The file the newest code text went to. */
  writing: string | null;
  /** True while the event stream for this build is broken and being retried. */
  lost: boolean;
  missing: boolean;
  apply: (b: Build) => void;
}

/** Follows one build over SSE: the whole Build object on every change, plus code text as it is written. */
export function useBuild(id: string | null): Live {
  const [build, setBuild] = useState<Build | null>(null);
  const [files, setFiles] = useState<Files>({});
  const [writing, setWriting] = useState<string | null>(null);
  const [lost, setLost] = useState(false);
  const [missing, setMissing] = useState(false);
  const store = useRef<{ id: string | null; files: Files; touched: Record<string, number>; seq: number; frame: number }>({ id: null, files: {}, touched: {}, seq: 0, frame: 0 });

  const flush = useCallback(() => {
    const s = store.current;
    if (s.frame) return;
    s.frame = requestAnimationFrame(() => { s.frame = 0; setFiles({ ...s.files }); });
  }, []);

  useEffect(() => {
    const s = store.current;
    cancelAnimationFrame(s.frame);
    Object.assign(s, { id, files: {}, touched: {}, seq: 0, frame: 0 });
    setFiles({}); setWriting(null); setLost(false); setMissing(false);
    setBuild(prev => (prev?.id === id ? prev : null));
    if (!id) return;
    let es: EventSource | null = null, timer = 0, gone = false;
    const open = () => {
      es = new EventSource(`/api/builds/${encodeURIComponent(id)}/events`);
      es.onopen = () => setLost(false);
      es.onmessage = m => {
        let e: { type?: string; build?: Build; file?: string; text?: string; reset?: boolean };
        try { e = JSON.parse(m.data); } catch { return; }
        setLost(false);
        if (e.type === "build" && e.build) setBuild(e.build);
        else if (e.type === "code" && e.file) {
          s.files[e.file] = (e.reset ? "" : s.files[e.file] ?? "") + (e.text ?? "");
          s.touched[e.file] = ++s.seq;
          setWriting(e.file); flush();
        }
      };
      es.onerror = () => {
        es?.close();
        if (gone) return;
        setLost(true);
        api.build(id).catch((err: { status?: number }) => { if (err.status === 404 && !gone) setMissing(true); });
        timer = window.setTimeout(open, 2000);
      };
    };
    open();
    return () => { gone = true; es?.close(); window.clearTimeout(timer); };
  }, [id, flush]);

  // The saved files of the newest version. Files that received code text after the request started are newer: keep those.
  const version = build && build.id === id ? build.version : 0;
  useEffect(() => {
    if (!id || !version) return;
    let off = false, timer = 0;
    const s = store.current, since = s.seq;
    const load = () => api.files(id, version).then(f => {
      if (off || s.id !== id) return;
      for (const [name, text] of Object.entries(f)) if ((s.touched[name] ?? 0) <= since) s.files[name] = text;
      flush();
    }).catch(() => { if (!off) timer = window.setTimeout(load, 3000); });
    void load();
    return () => { off = true; window.clearTimeout(timer); };
  }, [id, version, flush]);

  const apply = useCallback((b: Build) => { if (b.id === store.current.id) setBuild(b); }, []);
  return { build: build && build.id === id ? build : null, files, writing, lost, missing, apply };
}
