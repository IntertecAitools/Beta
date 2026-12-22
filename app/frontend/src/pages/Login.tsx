import { useState } from "react";
import { User } from "../api";
import type { LoginIn } from "../contracts";
import { useApp, useFeature } from "../features";
import type { PageProps } from "../pages";
import { FeatureButton, useAction } from "./common";

/** Sign-in (AUTH-LOGIN, NOT-BUILT). With DEMO_MODE on, the demo-user picker stays the way in. */
export function Login({ users, switchUser, go }: PageProps) {
  const { meta, user } = useApp();
  const login = useFeature("AUTH-LOGIN");
  const [form, setForm] = useState<LoginIn>({ username: "", password: "" });
  const act = useAction();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const u = await act.run<User>("/api/auth/login", "POST", form);
    if (u) { switchUser(u.id); go("overview"); }
  };

  return (
    <div>
      <h1>Sign in</h1>
      <div className="cols">
        <form className="panel" onSubmit={submit} aria-label="Sign in">
          <b>Account</b>
          <div className="form-grid">
            <label>User name<input autoComplete="username" value={form.username} disabled={!login.built}
              onChange={(e) => setForm({ ...form, username: e.target.value })} /></label>
            <label>Password<input type="password" autoComplete="current-password" value={form.password} disabled={!login.built}
              onChange={(e) => setForm({ ...form, password: e.target.value })} /></label>
          </div>
          <FeatureButton feature="AUTH-LOGIN" className="primary" type="submit"
            disabled={act.busy || !form.username || !form.password}>Sign in</FeatureButton>
          {act.view}
        </form>

        {meta?.demo_mode && (
          <div className="panel">
            <b>Demo mode: continue as a demo user</b>
            <p className="small">No password. Each demo user holds one role; the server checks the role on every action.</p>
            <div className="groups">
              {users.map((u) => (
                <button key={u.id} className={`grp ${user?.id === u.id ? "active" : ""}`}
                  onClick={() => { switchUser(u.id); go("overview"); }}>
                  <b>{u.role}</b><br /><span className="small">{u.name}</span>
                </button>
              ))}
            </div>
          </div>
        )}
        {meta && !meta.demo_mode && !login.built && (
          <div className="error">Demo mode is off and sign-in is not built, so no one can use the app. Set BETA_DEMO_MODE=1.</div>
        )}
      </div>
    </div>
  );
}
