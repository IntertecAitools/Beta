// Shared bits for the screens added in the frontend pass.
import { ButtonHTMLAttributes, useState } from "react";
import { api, ApiError } from "../api";
import { useFeature } from "../features";

/** Runs a write against the API; keeps its error (including 501 "not built") for display. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ kind: "error" | "ok"; text: string } | null>(null);
  const run = async <T,>(path: string, method: string, body?: unknown, ok?: string): Promise<T | null> => {
    setBusy(true); setMsg(null);
    try {
      const init: RequestInit = { method };
      if (body instanceof FormData) init.body = body; else if (body !== undefined) init.body = JSON.stringify(body);
      const r = await api<T>(path, init);
      if (ok) setMsg({ kind: "ok", text: ok });
      return r;
    } catch (e) {
      const err = e as ApiError;
      setMsg({ kind: "error", text: err.notBuilt ? `Not built yet: ${err.message}` : err.message });
      return null;
    } finally { setBusy(false); }
  };
  const view = msg ? <div className={msg.kind === "error" ? "error" : "ok-box"} role={msg.kind === "error" ? "alert" : "status"}>{msg.text}</div> : null;
  return { run, busy, view };
}

/** A button that is disabled while its feature is NOT-BUILT, saying why. */
export function FeatureButton({ feature, disabled, title, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { feature: string }) {
  const f = useFeature(feature);
  const why = !f.built ? `Not built yet (${f.feature_id})` : title;
  return <button {...rest} disabled={disabled || !f.built} title={why} />;
}

export const pct = (x: number) => `${(x * 100).toFixed(0)}%`;
