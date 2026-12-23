import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";

/** iPhone 17 Pro in points: the screen, and the black edge around it. */
const W = 402, H = 874, EDGE = 14, FULL_W = W + EDGE * 2 + 8, FULL_H = H + EDGE * 2;

/** Any CSS colour as red, green and blue. Null if it is not one: the colour comes from the app's own page. */
function rgb(c: string): [number, number, number] | null {
  if (c.length > 80 || !CSS.supports("color", c)) return null;
  const x = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d");
  if (!x) return null;
  x.fillStyle = c; x.fillRect(0, 0, 1, 1);
  const d = x.getImageData(0, 0, 1, 1).data;
  return [d[0], d[1], d[2]];
}
const clockNow = () => { const d = new Date(); return `${d.getHours()}:${String(d.getMinutes()).padStart(2, "0")}`; };

/** An iPhone, laid out at its real size and zoomed to fit. CSS zoom, not a transform: a transform resizes a finished picture, which blurs the text. With `src` it runs the app, otherwise it shows its children. */
export function Phone({ src, title, colour, veil, children }: { src?: string; title: string; colour?: string; veil?: ReactNode; children?: ReactNode }) {
  const box = useRef<HTMLDivElement>(null), frame = useRef<HTMLIFrameElement>(null);
  const [scale, setScale] = useState(0), [seen, setSeen] = useState<string | null>(null), [time, setTime] = useState(clockNow);
  useLayoutEffect(() => {
    const el = box.current; if (!el) return;
    const fit = () => { const s = Math.min(1, el.clientWidth / FULL_W, el.clientHeight / FULL_H), px = W * devicePixelRatio; if (s > 0) setScale(Math.floor(s * px) / px); };     // whole pixels, so the app gets all 402 points. A hidden tab has no size: keep the last one
    fit(); const o = new ResizeObserver(fit); o.observe(el); return () => o.disconnect();
  }, []);
  useEffect(() => { const t = setInterval(() => setTime(clockNow()), 5000); return () => clearInterval(t); }, []);
  useEffect(() => { setSeen(null); }, [src]);
  useEffect(() => {
    const on = (e: MessageEvent) => { const c = (e.data as { screen?: unknown } | null)?.screen; if (frame.current && e.source === frame.current.contentWindow && typeof c === "string") setSeen(c); };
    addEventListener("message", on); return () => removeEventListener("message", on);
  }, []);
  const v = src ? rgb(seen ?? colour ?? "white") ?? [255, 255, 255] : null, dark = !!v && (v[0] * 299 + v[1] * 587 + v[2] * 114) / 1000 < 140;
  return (
    <div className="phonebox" ref={box}>
      <div className="phonesize" style={{ width: FULL_W * scale, height: FULL_H * scale }}>
        <div className="iphone" style={{ width: FULL_W, height: FULL_H, zoom: scale || 1, visibility: scale ? undefined : "hidden" }}>
          <i className="side l1" /><i className="side l2" /><i className="side l3" /><i className="side r1" />
          <div className="pbody"><div className={`screen ${v ? (dark && !veil ? "ondark" : "onlight") : "own"}`} style={v ? { background: `rgb(${v.join(" ")})` } : undefined}>
            <div className="ptop" aria-hidden="true"><span className="ptime">{time}</span><i className="island" />
              <span className="psigns">
                <svg width="19" height="12" viewBox="0 0 19 12"><rect x="0" y="7.5" width="3.2" height="4.5" rx="1" /><rect x="5" y="5" width="3.2" height="7" rx="1" /><rect x="10" y="2.5" width="3.2" height="9.5" rx="1" /><rect x="15" y="0" width="3.2" height="12" rx="1" /></svg>
                <svg width="17" height="12" viewBox="0 0 17 12" fill="none" stroke="currentColor" strokeWidth="2.1"><path d="M1 4.3a10.8 10.8 0 0 1 15 0M3.7 7.1a6.9 6.9 0 0 1 9.6 0" /><path d="M8.5 11.6 6.3 9.3a3.2 3.2 0 0 1 4.4 0z" fill="currentColor" stroke="none" /></svg>
                <svg width="27" height="13" viewBox="0 0 27 13"><rect x=".5" y=".5" width="23" height="12" rx="3.8" fill="none" stroke="currentColor" opacity=".4" /><rect x="2" y="2" width="20" height="9" rx="2.5" /><path d="M25 4.5v4c.8-.3 1.3-1.1 1.3-2s-.5-1.700-1.300-2z" opacity=".5" /></svg>
              </span></div>
            {src ? <iframe ref={frame} src={src} sandbox="allow-scripts allow-forms allow-modals" title={title} inert={!!veil} /> : <div className="pinside">{children}</div>}
            {src && veil}
            <i className="homebar" aria-hidden="true" />
          </div></div>
        </div>
      </div>
    </div>
  );
}
