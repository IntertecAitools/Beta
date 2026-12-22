import { PRESENT } from "./present";
// Feature flags (docs/feature_status.csv via /api/features) and the request states every screen shows:
// loading, empty, error and not built (the backend answers 501).
import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { api, ApiError, Feature, Meta, User } from "./api";

export type AppCtx = { features: Record<string, Feature>; user: User | null; meta: Meta | null };
export const AppContext = createContext<AppCtx>({ features: {}, user: null, meta: null });
export const useApp = () => useContext(AppContext);

/** The feature's row, or a NOT-BUILT placeholder while /api/features loads (actions stay disabled until then). */
export function useFeature(id: string): Feature & { built: boolean } {
  const f = useApp().features[id];
  const row = f ?? { feature_id: id, name: id, status: "NOT-BUILT", validated_on: "", note: "Feature status not loaded." };
  return { ...row, built: row.status !== "NOT-BUILT" };
}

export type ResourceState<T> =
  | { status: "loading" }
  | { status: "notbuilt"; message: string }
  | { status: "error"; message: string; code: number }
  | { status: "empty"; data: T }
  | { status: "ok"; data: T };

/** GET `path` once (and on reload). `isEmpty` decides the empty state. `path` null means "do not call". */
export function useResource<T>(path: string | null, isEmpty: (d: T) => boolean = defaultEmpty) {
  const [state, setState] = useState<ResourceState<T>>({ status: "loading" });
  const [n, setN] = useState(0);
  const reload = useCallback(() => setN((x) => x + 1), []);
  useEffect(() => {
    if (!path) return;
    let live = true;
    setState({ status: "loading" });
    api<T>(path).then((d) => { if (live) setState(isEmpty(d) ? { status: "empty", data: d } : { status: "ok", data: d }); })
      .catch((e: ApiError) => {
        if (!live) return;
        if (e.notBuilt) setState({ status: "notbuilt", message: e.message });
        else setState({ status: "error", message: e.message, code: e.status ?? 0 });
      });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, n]);
  return { state, reload };
}

function defaultEmpty(d: unknown) {
  if (Array.isArray(d)) return d.length === 0;
  return d === null || d === undefined;
}

/** Renders the non-data states of a resource; calls `children` with the data when there is some. */
export function Resource<T>({ state, empty, children, what }: {
  state: ResourceState<T>; empty: ReactNode; what: string; children: (d: T) => ReactNode;
}) {
  switch (state.status) {
    case "loading": return <div className="state state-loading" role="status">Loading {what}...</div>;
    case "notbuilt": return <NotBuiltState message={state.message} />;
    case "error": return <div className="error" role="alert">Could not load {what}: {state.message}</div>;
    case "empty": return <div className="state state-empty">{empty}</div>;
    default: return <>{children(state.data)}</>;
  }
}

export function NotBuiltState({ message }: { message: string }) {
  return (
    <div className="state state-notbuilt">
      <b>Not built yet.</b> The backend answered 501: {message} No data is shown, and the actions on this screen are disabled.
    </div>
  );
}

/** Status label for a feature flag. */
export function FlagBadge({ status }: { status: string }) {
  if (PRESENT) return null;
  const label = status === "BUILT" ? "Built" : status === "BUILT-UNVALIDATED" ? "Built, not validated" : "Not built yet";
  return <span className={`flagb flagb-${status.toLowerCase()}`}>{label}</span>;
}
