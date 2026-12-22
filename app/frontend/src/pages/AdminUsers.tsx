import { useState } from "react";
import type { AdminUser } from "../contracts";
import { Resource, useResource } from "../features";
import type { PageProps } from "../pages";
import { FeatureButton, useAction } from "./common";

/** Admin > Users (ADMIN-USERS). Roles offered are the demo roles from approval_matrix.csv, plus the Estimator. */
export function AdminUsers({ users }: PageProps) {
  const roles = Array.from(new Set(users.map((u) => u.role)));
  const list = useResource<AdminUser[]>("/api/admin/users");
  const act = useAction();
  const [form, setForm] = useState({ name: "", email: "", role: "" });
  const [roleEdits, setRoleEdits] = useState<Record<string, string>>({});

  const create = async () => {
    if (await act.run("/api/admin/users", "POST", form, "User created.")) { setForm({ name: "", email: "", role: "" }); list.reload(); }
  };
  const assign = async (id: string) => {
    if (await act.run(`/api/admin/users/${id}/role`, "PUT", { role: roleEdits[id] }, "Role assigned.")) list.reload();
  };

  return (
    <div>
      <h1>Admin: users and roles</h1>
      <p className="lead">Create users and assign each one role. Today the app has demo users only (one per role); see the header.</p>

      <div className="panel">
        <b>Create user</b>
        <div className="form-grid">
          <label>Name<input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
          <label>Email<input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
          <label>Role<select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            <option value="">Choose a role</option>{roles.map((r) => <option key={r}>{r}</option>)}</select></label>
        </div>
        <FeatureButton feature="ADMIN-USERS" className="primary" onClick={create}
          disabled={act.busy || !form.name || !form.email || !form.role}>Create user</FeatureButton>
        {act.view}
      </div>

      <h2>Users</h2>
      <Resource state={list.state} what="users" empty="No users yet. Create one above.">
        {(rows) => (
          <table className="grid">
            <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Active</th><th>Created</th><th>Assign role</th></tr></thead>
            <tbody>{rows.map((u) => (
              <tr key={u.id}><td>{u.name}</td><td>{u.email}</td><td>{u.role}</td><td>{u.active ? "yes" : "no"}</td>
                <td className="small">{u.created_at}</td>
                <td><select value={roleEdits[u.id] ?? u.role} onChange={(e) => setRoleEdits({ ...roleEdits, [u.id]: e.target.value })}>
                  {roles.map((r) => <option key={r}>{r}</option>)}</select>{" "}
                  <FeatureButton feature="ADMIN-USERS" disabled={act.busy || !roleEdits[u.id] || roleEdits[u.id] === u.role}
                    onClick={() => assign(u.id)}>Save</FeatureButton></td></tr>
            ))}</tbody>
          </table>
        )}
      </Resource>
    </div>
  );
}
