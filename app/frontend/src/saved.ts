import { useEffect, useState } from "react";

/** useState that survives a page refresh: the value is kept in this browser (localStorage) under "beta-saved:<key>".
 *  For work in progress only (choices, unsaved edits, an open record). Saved records live on the server. */
export function useSaved<T>(key: string, initial: T): [T, (v: T | ((p: T) => T)) => void] {
  const k = `beta-saved:${key}`;
  const [v, setV] = useState<T>(() => {
    try { const s = localStorage.getItem(k); return s === null ? initial : (JSON.parse(s) as T); } catch { return initial; }
  });
  useEffect(() => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage full or blocked */ } }, [k, v]);
  return [v, setV];
}

export function readSaved<T>(key: string): T | null {
  try { const s = localStorage.getItem(`beta-saved:${key}`); return s === null ? null : (JSON.parse(s) as T); } catch { return null; }
}
