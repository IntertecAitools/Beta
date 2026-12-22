import { type CSSProperties, type FormEvent, type JSX, useEffect, useId, useRef, useState } from "react";
import { api, User } from "../api";
import { IconCalc, IconChat, IconDrawing, IconFan, IconInbox, IconList } from "./Icons";
import { Uc5Chat } from "../pages/Uc5Chat";
import { type BoardData, fmtValue } from "./GoldBoards";

/** Entry screens (landing page, sign-in), the light/dark switch and the floating ERP assistant. No logo: none exists. */

export type Theme = "light" | "dark";
export function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(() => (localStorage.getItem("beta-theme") === "light" ? "light" : "dark"));
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("beta-theme", theme);
  }, [theme]);
  return [theme, () => setTheme((t) => (t === "dark" ? "light" : "dark"))];
}

export function ThemeToggle({ theme, toggle }: { theme: Theme; toggle: () => void }) {
  return (
    <button type="button" className="theme-toggle" onClick={toggle} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
      title={theme === "dark" ? "Light theme" : "Dark theme"}>
      {theme === "dark" ? (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
      ) : (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>
      )}
    </button>
  );
}

type Vol = { x: number; y: number; w: number; d: number; z0: number; f: number };
/** A glass-and-steel building in isometric view, drawn from a few volumes (no picture is used). */
export function Building({ className = "", label = "Wireframe of a building" }: { className?: string; label?: string }) {
  const s = 22, h = 15, ox = 330, oy = 330;
  const P = (x: number, y: number, z: number) => `${(ox + (x - y) * s * 0.866).toFixed(1)},${(oy + (x + y) * s * 0.5 - z * h).toFixed(1)}`;
  const vols: Vol[] = [
    { x: 0, y: 0, w: 12, d: 8, z0: 0, f: 3 },     // podium
    { x: 1, y: 1, w: 6, d: 5, z0: 3, f: 11 },     // tower
    { x: 8, y: 1, w: 3, d: 5, z0: 3, f: 6 },      // wing
    { x: 2, y: 2, w: 4, d: 3, z0: 14, f: 2 },     // crown
  ];
  const faces: JSX.Element[] = [];
  const lines: string[] = [];
  const byFloor: string[][] = [];               // the same lines, grouped by the floor they belong to
  const seg = (a: string, b: string, z: number) => { const l = `M${a}L${b}`; lines.push(l); (byFloor[z] ??= []).push(l); };
  vols.forEach((v, k) => {
    const { x, y, w, d, z0, f } = v, top = z0 + f;
    faces.push(<polygon key={`l${k}`} className="bw-face-l" points={[P(x, y + d, z0), P(x + w, y + d, z0), P(x + w, y + d, top), P(x, y + d, top)].join(" ")} />);
    faces.push(<polygon key={`r${k}`} className="bw-face-r" points={[P(x + w, y, z0), P(x + w, y + d, z0), P(x + w, y + d, top), P(x + w, y, top)].join(" ")} />);
    faces.push(<polygon key={`t${k}`} className="bw-face-t" points={[P(x, y, top), P(x + w, y, top), P(x + w, y + d, top), P(x, y + d, top)].join(" ")} />);
    for (let z = z0; z <= top; z++) {                       // floor slabs on the two visible faces
      seg(P(x, y + d, z), P(x + w, y + d, z), z); seg(P(x + w, y + d, z), P(x + w, y, z), z);
    }
    for (let z = z0; z < top; z++) {                        // mullions, one storey at a time
      for (let i = 0; i <= w; i++) seg(P(x + i, y + d, z), P(x + i, y + d, z + 1), z + 1);
      for (let j = 0; j <= d; j++) seg(P(x + w, y + j, z), P(x + w, y + j, z + 1), z + 1);
      seg(P(x, y, z), P(x, y, z + 1), z + 1);
    }
    seg(P(x, y, top), P(x + w, y, top), top); seg(P(x, y, top), P(x, y + d, top), top);   // roof edges
  });
  // A few lit windows on the tower's front and the wing's side: [volume, along, floor]
  const lit: [number, number, number][] = [[1, 1, 5], [1, 3, 8], [1, 4, 11], [1, 2, 12], [1, 5, 6], [1, 0, 9], [2, 1, 4], [2, 2, 7], [0, 6, 1], [0, 2, 0]];
  const windows = lit.map(([vi, a, z], k) => {
    const v = vols[vi], zz = v.z0 + z, y = v.y + v.d;
    const pts = vi === 2
      ? [P(v.x + v.w, v.y + a, zz), P(v.x + v.w, v.y + a + 1, zz), P(v.x + v.w, v.y + a + 1, zz + 1), P(v.x + v.w, v.y + a, zz + 1)]
      : [P(v.x + a, y, zz), P(v.x + a + 1, y, zz), P(v.x + a + 1, y, zz + 1), P(v.x + a, y, zz + 1)];
    return <polygon key={k} className="bw-win" style={{ animationDelay: `${2.6 + (k * 1.37) % 6}s` }} points={pts.join(" ")} />;
  });
  const uid = useId().replace(/:/g, "");
  const grid: string[] = [];
  for (let i = -4; i <= 16; i += 2) grid.push(`M${P(i, -4, 0)}L${P(i, 12, 0)}`);
  for (let j = -4; j <= 12; j += 2) grid.push(`M${P(-4, j, 0)}L${P(16, j, 0)}`);
  return (
    <svg className={`building ${className}`} viewBox="60 20 560 460" role={label ? "img" : undefined} aria-label={label || undefined} aria-hidden={label ? undefined : true}>
      <defs>
        <radialGradient id={`g${uid}`} cx="50%" cy="78%" r="50%"><stop offset="0%" stopColor="var(--c-wire)" stopOpacity="0.35" /><stop offset="100%" stopColor="var(--c-wire)" stopOpacity="0" /></radialGradient>
        <linearGradient id={`s${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="white" stopOpacity="0" /><stop offset="50%" stopColor="white" stopOpacity="1" /><stop offset="100%" stopColor="white" stopOpacity="0" />
        </linearGradient>
        <mask id={`m${uid}`} maskUnits="userSpaceOnUse" x="60" y="20" width="560" height="460">
          <rect className="bw-scan-band" x="60" y="0" width="560" height="110" fill={`url(#s${uid})`} />
        </mask>
      </defs>
      <g className="bw-float">
        <ellipse className="bw-pool" cx="330" cy="400" rx="260" ry="70" fill={`url(#g${uid})`} />
        <path className="bw-grid" d={grid.join("")} />
        <g className="bw-faces">{faces}</g>
        <g className="bw-lines">{byFloor.map((f, z) => f && <path key={z} className="bw-line" style={{ animationDelay: `${0.25 + z * 0.1}s` }} d={f.join("")} />)}</g>
        <g className="bw-wins">{windows}</g>
        <path className="bw-scan" d={lines.join("")} mask={`url(#m${uid})`} />
      </g>
    </svg>
  );
}

/** Counts a figure such as "AED 59.5M" or "768.1 h" up from zero, keeping its prefix, decimals and unit. */
export function CountUp({ text, ms = 1400 }: { text: string; ms?: number }) {
  const m = /^(\D*?)([\d,]+(?:\.\d+)?)(.*)$/.exec(text);
  const [shown, setShown] = useState(m ? `${m[1]}0${m[3]}` : text);
  const raf = useRef(0);
  useEffect(() => {
    if (!m || typeof window.matchMedia !== "function" || window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setShown(text); return; }
    const target = Number(m[2].replace(/,/g, "")), dec = (m[2].split(".")[1] ?? "").length, t0 = performance.now();
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3);
      setShown(`${m[1]}${(target * e).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec })}${m[3]}`);
      if (k < 1) raf.current = requestAnimationFrame(step);
    };
    raf.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf.current);
  }, [text]); // eslint-disable-line react-hooks/exhaustive-deps
  return <>{shown}</>;
}

const d = (s: string) => ({ "--d": s }) as CSSProperties;

export function Landing({ onSignIn }: { onSignIn: () => void }) {
  const [d1, setD1] = useState<BoardData | null>(null);
  const [d4, setD4] = useState<BoardData | null>(null);
  useEffect(() => {
    api<BoardData>("/api/prism/boards/D1").then(setD1).catch(() => undefined);
    api<BoardData>("/api/prism/boards/D4").then(setD4).catch(() => undefined);
  }, []);
  const tile = (b: BoardData | null, label: string) => {
    const t = b?.tiles.find((x) => x.label === label);
    return t ? fmtValue(t.value, t.fmt) : "—";
  };
  const stats = [
    [tile(d1, "Hours saved by AI"), "Engineering hours saved"],
    [tile(d1, "Value quoted"), "Quoted through the app"],
    [tile(d1, "Win rate"), "Quotation win rate"],
    [tile(d4, "Countries"), "Partner countries"],
  ];
  return (
    <div className="landing">
      <header className="landing-nav">
        <span className="landing-brand">Beta Industrial <b>Design-to-Quote</b></span>
        <nav aria-label="Landing">
          <a href="#capabilities">Capabilities</a>
          <a href="#platform">Data platform</a>
          <a href="#figures">Figures</a>
        </nav>
        <button type="button" className="landing-cta-small" onClick={onSignIn}>Sign in →</button>
      </header>
      <section className="landing-hero">
        <div>
          <p className="landing-kicker rise" style={d("0.1s")}>— MEP design · costing · ERP</p>
          <h1><span className="rise line" style={d("0.2s")}>Engineering the</span>
            <b className="rise line" style={d("0.35s")}>Next Dimension</b>
            <em className="rise line" style={d("0.5s")}>of Construction.</em></h1>
          <p className="landing-lead rise" style={d("0.65s")}>AI-assisted take-off, HVAC selection, schedules, costing and an ERP assistant for Beta Industrial's
            engineers and sales teams, on one governed data platform.</p>
          <div className="landing-actions rise" style={d("0.8s")}>
            <button type="button" className="landing-cta" onClick={onSignIn}>Sign in to the platform →</button>
            <a href="#capabilities" className="landing-link">Explore capabilities ↓</a>
          </div>
        </div>
        <Building className="landing-tower" />
      </section>
      <section id="figures" className="landing-stats" aria-label="Figures from Beta's data platform">
        {stats.map(([v, l], i) => <div key={l} className="rise" style={d(`${0.9 + i * 0.12}s`)}><b>{v === "—" ? v : <CountUp text={v} />}</b><span>{l}</span></div>)}
      </section>
      <section id="capabilities" className="landing-caps">
        {[
          ["Drawing take-off", "Detects devices on DWG, DXF and PDF drawings and counts them per floor."],
          ["HVAC selection", "Selects air outlets against velocity and pressure-drop limits, single or by schedule."],
          ["Floor schedules", "Builds the floor schedule from the take-off, with drill-down to every device."],
          ["Costing and quotes", "Costs the bill of quantities, routes it for approval and posts it to the ERP."],
          ["Partner requests", "Checks partner requests for missing fields and drafts the reply for approval."],
          ["ERP assistant", "Answers ERP questions in plain English, with a cited source for every figure."],
        ].map(([t, x]) => <div key={t} className="landing-cap"><b>{t}</b><p>{x}</p></div>)}
      </section>
      <section id="platform" className="landing-platform">
        <b>Beta data platform</b> · NiFi → Ozone → Spark → Iceberg → Trino → Superset. Every figure on this page is read from its gold views.
      </section>
    </div>
  );
}

export function SignIn({ onSignedIn, onBack }: { onSignedIn: (u: User) => void; onBack: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setErr("");
    try {
      const r = await fetch("/api/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username, password }) });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "Sign-in failed.");
      onSignedIn(j as User);
    } catch (x) {
      setErr((x as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="signin-page">
      <Building className="signin-art" label="" />
      <form className="signin-card rise" style={d("0.25s")} onSubmit={submit}>
        <button type="button" className="landing-link" onClick={onBack}>← Back</button>
        <p className="signin-brand">Beta Industrial <b>Design-to-Quote</b></p>
        <h1>Sign in</h1>
        <p className="small">Use your platform account.</p>
        <label className="field">Username
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoFocus required />
        </label>
        <label className="field">Password
          <span className="pw">
            <input type={show ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
            <button type="button" className="pw-toggle" onClick={() => setShow((v) => !v)} aria-label={show ? "Hide password" : "Show password"}>{show ? "Hide" : "Show"}</button>
          </span>
        </label>
        {err && <p className="signin-error" role="alert">{err}</p>}
        <button type="submit" className="signin-submit" disabled={busy || !username || !password}>{busy ? "Signing in…" : "Sign in →"}</button>
      </form>
    </div>
  );
}

const MODULES: [string, string, string, string][] = [
  ["uc1a", "Drawing take-off", "Count symbols per floor", "Drawing"],
  ["uc1b-single", "HVAC selection", "Pick outlets from Beta's tables", "Fan"],
  ["uc2", "Floor schedules", "Quantities with 5% spare", "List"],
  ["uc3-costing", "Costing and quotes", "Price, approve, post to ERP", "Calc"],
  ["uc4-triage", "Partner requests", "Find what is missing", "Inbox"],
  ["uc5-chat", "ERP assistant", "Ask in plain English", "Chat"],
];
const ICON = { Drawing: IconDrawing, Fan: IconFan, List: IconList, Calc: IconCalc, Inbox: IconInbox, Chat: IconChat };

/** How the platform works, in one row: the six steps, and the data platform under them. */
export function PlatformFlow() {
  const steps = ["Upload drawings", "Analyse and select", "Extract quantities", "Cost and quote", "Partner request", "ERP assist"];
  return (
    <section className="pf" aria-label="How the platform works">
      <h2 className="dash-h2">How the platform works</h2>
      <ol className="pf-steps">
        {steps.map((t, i) => <li key={t}><span className="pf-n">{i + 1}</span>{t}</li>)}
      </ol>
      <a className="pf-base" href="#prism">
        <b>Beta data platform</b>
        <span>NiFi → Ozone → Spark → Iceberg → Trino. Every step above reads and writes Beta's governed data here.</span>
        <span className="pf-go">Open Insights →</span>
      </a>
    </section>
  );
}

/** The Overview's top: welcome, the six work areas, and the building. */
export function DashHero({ user }: { user?: User | null }) {
  return (
    <section className="dash-hero">
      <div className="dash-hero-text">
        <p className="dash-kicker rise" style={d("0.05s")}>Welcome to Beta Industrial{user ? ` · ${user.role}` : ""}</p>
        <h1><span className="rise line" style={d("0.15s")}>Engineering intelligence.</span>
          <span className="rise line accent" style={d("0.3s")}>Smarter decisions.</span></h1>
        <p className="lead rise" style={d("0.45s")}>From the drawing to the approved quotation, on Beta's own data.</p>
      </div>
      <Building className="dash-hero-art" label="" />
      <div className="dash-modules">
        {MODULES.map(([id, title, text, icon], i) => {
          const I = ICON[icon as keyof typeof ICON];
          return (
            <a key={id} href={`#${id}`} className="dash-module rise" style={d(`${0.55 + i * 0.08}s`)}>
              <span className="dash-module-icon"><I size={20} /></span>
              <b>{title}</b>
              <span>{text}</span>
              <span className="dash-module-go" aria-hidden="true">→</span>
            </a>
          );
        })}
      </div>
    </section>
  );
}

/** The ERP assistant, one click away on every screen. */
export function AssistantBubble() {
  const [open, setOpen] = useState(false);
  return (
    <>
      {open && (
        <div className="ai-panel" role="dialog" aria-label="ERP assistant">
          <div className="ai-panel-head">
            <b>ERP assistant</b><span className="small">Answers from Beta's data, every figure cited</span>
            <button type="button" onClick={() => setOpen(false)} aria-label="Close the assistant">✕</button>
          </div>
          <div className="ai-panel-body"><Uc5Chat compact /></div>
        </div>
      )}
      <button type="button" className={`ai-bubble ${open ? "on" : ""}`} onClick={() => setOpen((o) => !o)}
        aria-label={open ? "Close the ERP assistant" : "Open the ERP assistant"} title="ERP assistant">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.4A8 8 0 1 1 21 12z" /><path d="M8.5 11h.01M12 11h.01M15.5 11h.01" strokeLinecap="round" strokeWidth="3" />
        </svg>
      </button>
    </>
  );
}
