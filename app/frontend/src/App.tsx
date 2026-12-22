import { PRESENT } from "./present";
import { ReactNode, useEffect, useState } from "react";
import { api, Feature, getUserId, Meta, Project, setUserId, Step, User } from "./api";
import { AppContext, FlagBadge } from "./features";
import { findRoute, NAV, viewOnly } from "./nav";
import { GROUP_ICONS, IconChart, IconHome } from "./components/Icons";
import { PAGES } from "./pages";
import { rememberUsers } from "./userLabel";
import { AssistantBubble, Landing, SignIn, ThemeToggle, useTheme } from "./components/Entry";
import { NotificationBell } from "./components/Notifications";

// Pages hidden from the menu in presentation mode open the overview instead, even by typing their address.
// Not-built screens are listed too, so they stay hidden even where the server cannot read docs/feature_status.csv.
const PRESENT_HIDDEN = new Set(["build-status", "admin-integrations", "data",
  "verify-queue", "uc1b-pdf-import", "handoff", "uc2-hvac", "uc3-rules", "uc3-ratios", "admin-users"]);

function currentRoute() {
  const r = window.location.hash.replace(/^#/, "") || "overview";
  return PRESENT && PRESENT_HIDDEN.has(r) ? "overview" : r;
}

export default function App() {
  const [route, setRoute] = useState(currentRoute());
  const [steps, setSteps] = useState<Step[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [user, setUser] = useState<User | null>(null);
  const [project, setProject] = useState<Project | null>(null);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [features, setFeatures] = useState<Record<string, Feature>>({});
  const [featErr, setFeatErr] = useState("");
  const [err, setErr] = useState("");
  const [health, setHealth] = useState<"" | "ok" | "down">("");
  const [theme, toggleTheme] = useTheme();
  // Landing page, then sign-in, then the app. ?user=<id> (the headless screenshots) goes straight in.
  const [entry, setEntry] = useState<"landing" | "signin" | null>(() =>
    localStorage.getItem("beta-signed-in") === "1" || new URLSearchParams(window.location.search).get("user") ? null : "landing");

  useEffect(() => {
    const onHash = () => setRoute(currentRoute());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    // ?user=<id> preselects a demo user (used by the headless screenshot script).
    const q = new URLSearchParams(window.location.search).get("user");
    if (q) setUserId(q);
    Promise.all([
      api<Step[]>("/api/steps"), api<User[]>("/api/users"), api<Project[]>("/api/projects"), api<Meta>("/api/meta"),
    ]).then(([s, u, p, m]) => {
      setSteps(s); setUsers(u); rememberUsers(u); setProject(p[0] ?? null); setMeta(m);
      const saved = u.find((x) => x.id === getUserId());
      const initial = saved ?? u[0];
      setUserId(initial.id); setUser(initial);
    }).catch((e) => setErr(`Cannot reach the API: ${e.message}`));
    api<{ status: string }>("/api/health").then((h) => setHealth(h.status === "ok" ? "ok" : "down")).catch(() => setHealth("down"));
    api<Feature[]>("/api/features")
      .then((fs) => setFeatures(Object.fromEntries(fs.map((f) => [f.feature_id, f]))))
      .catch((e) => setFeatErr(`Feature status could not be loaded (${e.message}); every action is disabled.`));
  }, []);

  const switchUser = async (id: string) => {
    try {
      const u = await api<User>("/api/session", { method: "POST", body: JSON.stringify({ user_id: id }) });
      setUserId(u.id); setUser(u);
    } catch (e) { setErr(String((e as Error).message)); }
  };

  const pick = async (id: string) => {
    await switchUser(id);
    localStorage.setItem("beta-signed-in", "1");
    setEntry(null);
    window.location.hash = "overview";
  };
  const signOut = () => { localStorage.removeItem("beta-signed-in"); setEntry("landing"); };

  if (entry === "landing") return <Landing onSignIn={() => setEntry("signin")} />;
  if (entry === "signin") return <SignIn onSignedIn={(u) => pick(u.id)} onBack={() => setEntry("landing")} />;

  const found = findRoute(route);
  const Page = PAGES[route];
  const go = (id: string) => { window.location.hash = id; };
  const vo = found ? viewOnly(found.item, user, meta) : null;

  return (
    <AppContext.Provider value={{ features, user, meta }}>
      <div className="shell">
        <nav className="sidenav" aria-label="Main">
          <div className="side-brand">
            <span className="brand-name">Beta Industrial<span className="brand-accent"> Design-to-Quote</span></span>
            {!PRESENT && <span className="brand-sub">on stand-in and synthetic data</span>}
          </div>
          {NAV.map((g) => {
            const Icon = GROUP_ICONS[g.id];
            return (
              <div key={g.id} className="nav-group">
                {g.title && <div className="nav-title">{Icon && <Icon size={18} />}<span>{g.title}</span></div>}
                {g.items.map((it) => {
                  const itemVo = viewOnly(it, user, meta);
                  const notBuilt = it.features.length > 0 && it.features.every((f) => features[f]?.status === "NOT-BUILT");
                  const ItemIcon = g.id === "home" && it.id === "overview" ? IconHome : g.id === "home" && it.id === "prism" ? IconChart : null;
                  if (PRESENT && (notBuilt || PRESENT_HIDDEN.has(it.id))) return null;
                  return (
                    <a key={it.id} className={route === it.id ? "active" : ""} href={`#${it.id}`}
                      aria-current={route === it.id ? "page" : undefined}>
                      <span className="nav-label">{ItemIcon && <ItemIcon size={18} />}{PRESENT ? it.title.replace(" (simulated portal)", "").replace("Simulated history", "Question history").replace("Demo data", "Data reset") : it.title}</span>
                      {(notBuilt || itemVo) && (
                        <span className="nav-tags">
                          {notBuilt && <span className="nav-tag nav-tag-nb">not built</span>}
                          {itemVo && <span className="nav-tag" title={itemVo}>view only</span>}
                        </span>
                      )}
                    </a>
                  );
                })}
              </div>
            );
          })}
          <div className="side-status" title="From /api/health">
            <span className={`dot ${health === "ok" ? "dot-ok" : health === "down" ? "dot-bad" : ""}`} />
            <span><b>Data platform</b><br /><span className="small">{health === "ok" ? "Connected" : health === "down" ? "Not reachable" : "Checking..."}</span></span>
          </div>
        </nav>

        <header className="topbar">
          <div className="top-left">
            {project && <span className="proj" title={project.role}>{project.project_id} {project.project_name}</span>}
          </div>
          <div className="who">
            {user && <NotificationBell userId={user.id} />}
            <ThemeToggle theme={theme} toggle={toggleTheme} />
            {meta?.demo_mode ? (
              <label className="picker">
                <span>{PRESENT ? "User" : "Demo user"}</span>
                <select value={user?.id ?? ""} onChange={(e) => switchUser(e.target.value)} aria-label="Demo user">
                  {users.map((u) => <option key={u.id} value={u.id}>{u.role}</option>)}
                </select>
                {!PRESENT && <a href="#login">no real authentication</a>}
              </label>
            ) : (
              meta && <a className="signin" href="#login">Sign in</a>
            )}
            {user && (
              <span className="user">
                <span className="avatar" aria-hidden="true">{initials(user.name)}</span>
                <span className="user-name">{user.name}</span>
                <span className="role-badge" title="Role of the current user">{user.role}</span>
              </span>
            )}
            <button type="button" className="signout" onClick={signOut}>Sign out</button>
          </div>
        </header>

        <main>
          <div className="crumbs" aria-label="Breadcrumbs">
            <a href="#overview">Overview</a>
            {found?.group && <><span className="crumb-sep">/</span><span>{found.group.title}</span></>}
            {found && found.item.id !== "overview" && <><span className="crumb-sep">/</span><span>{found.item.title}</span></>}
          </div>

          {/* The one place for status banners: errors, role, and the feature flags of this screen. */}
          <div className="banners" aria-live="polite">
            {err && !PRESENT && <div className="error">{err}</div>}
            {featErr && !PRESENT && <div className="error">{featErr}</div>}
            {vo && <div className="banner banner-info">{vo}.</div>}
            {found?.item.features.map((fid) => {
              const f = features[fid];
              if (!f || f.status === "BUILT" || PRESENT) return null;
              return (
                <div key={fid} className={`banner ${f.status === "NOT-BUILT" ? "banner-notbuilt" : "banner-unvalidated"}`}>
                  <FlagBadge status={f.status} /> <b>{f.name}.</b> {f.note}
                </div>
              );
            })}
          </div>

          {/* Screens call the API as the current user, so they render once the shell knows who that is. */}
          {!user ? (!err && <div className="state state-loading" role="status">Loading...</div>)
            : Page ? <Page steps={steps} project={project} meta={meta} go={go} users={users} switchUser={switchUser} />
            : <Unknown route={route} />}
        </main>

        {!PRESENT && <footer className="foot">Demo build, not Beta-certified</footer>}
        {user && <AssistantBubble />}
      </div>
    </AppContext.Provider>
  );
}

/** "Demo GM Sales" -> "GS": the role's initials, not a picture of anyone. */
function initials(name: string) {
  const words = name.replace(/^Demo\s+/, "").split(/\s+/).filter(Boolean);
  return (words.length > 1 ? words[0][0] + words[words.length - 1][0] : words[0]?.slice(0, 2) ?? "?").toUpperCase();
}

function Unknown({ route }: { route: string }): ReactNode {
  return <div className="error">There is no screen called "{route}". Pick one from the navigation.</div>;
}
