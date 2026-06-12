import { redirect } from "next/navigation";
import { Plus, Trash2 } from "lucide-react";
import { getMe, api } from "@/lib/api";
import {
  adminCreateProject,
  adminCreateUser,
  adminDeleteProject,
  adminUpdateUser,
} from "@/app/admin-actions";
import { Avatar, Card, PageHeader } from "@/components/ui";
import { AutoSaveForm, AutoSaveStatus } from "@/components/auto-save-form";
import type { ApiUser, ApiProject } from "@/lib/types";

export const metadata = { title: "Admin" };

export default async function AdminPage() {
  const me = await getMe();
  if (!me.user.isAdmin) redirect("/");

  const [users, projects] = await Promise.all([
    api<ApiUser[]>("/api/users").then((u) => [...u].sort((a, b) => a.name.localeCompare(b.name))),
    api<ApiProject[]>("/api/projects").then((p) => [...p].sort((a, b) => a.name.localeCompare(b.name))),
  ]);

  return (
    <>
      <PageHeader
        title="Admin"
        subtitle="Org chart, access and projects. Manager assignments drive who can see whom."
      />

      <Card className="card-pad">
        <h3 className="section-title mb-1">People</h3>
        <p className="mb-4 text-xs text-neutral-400">
          Sign-in is email + password (set passwords here). A person with no manager is a
          top-of-chain (CEO-style) account — they see everyone below them. Admins see everything
          regardless. &quot;Reports to&quot; is what drives visibility.
        </p>
        <div className="space-y-2">
          {users.map((u) => (
            <AutoSaveForm
              key={u.id}
              action={adminUpdateUser}
              className="grid grid-cols-2 items-end gap-2 rounded-xl border border-line/80 p-3 md:grid-cols-12"
            >
              <input type="hidden" name="userId" value={u.id} />
              <div className="col-span-2 flex items-center gap-2 md:col-span-2">
                <Avatar name={u.name} size="sm" />
                <input name="name" defaultValue={u.name} className="input py-1.5 text-xs font-medium" />
              </div>
              <div className="md:col-span-3">
                <label className="label">Email (M365)</label>
                <input name="email" type="email" defaultValue={u.email} className="input py-1.5 text-xs" />
              </div>
              <div className="md:col-span-2">
                <label className="label">Role title</label>
                <input name="roleTitle" defaultValue={u.roleTitle} className="input py-1.5 text-xs" />
              </div>
              <div className="md:col-span-2">
                <label className="label">Reports to</label>
                <select name="managerId" defaultValue={u.managerId ?? ""} className="input py-1.5 text-xs">
                  <option value="">— No manager (top) —</option>
                  {users
                    .filter((m) => m.id !== u.id)
                    .map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="label">Project</label>
                <select name="projectId" defaultValue={u.projectId ?? ""} className="input py-1.5 text-xs">
                  <option value="">—</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="md:col-span-1">
                <label className="label">Alloc %</label>
                <input
                  name="allocationPct"
                  type="number"
                  min={0}
                  max={100}
                  defaultValue={u.allocationPct}
                  className="input py-1.5 text-xs tabular-nums"
                />
              </div>
              <div className="col-span-2 md:col-span-2">
                <label className="label">Set / reset password</label>
                <input
                  name="newPassword"
                  type="password"
                  minLength={8}
                  placeholder="Leave blank to keep"
                  autoComplete="new-password"
                  className="input py-1.5 text-xs"
                />
              </div>
              <div className="col-span-2 flex items-center justify-between gap-3 md:col-span-12">
                <div className="flex items-center gap-4 text-xs text-neutral-500">
                  <label className="flex cursor-pointer items-center gap-1.5">
                    <input type="checkbox" name="isAdmin" defaultChecked={u.isAdmin} className="accent-brand-600" />
                    Admin
                  </label>
                  <label className="flex cursor-pointer items-center gap-1.5">
                    <input type="checkbox" name="active" defaultChecked={u.active} className="accent-brand-600" />
                    Active
                  </label>
                  {u.id === me.user.id ? <span className="text-[10px] text-neutral-300">(this is you)</span> : null}
                </div>
                <AutoSaveStatus />
              </div>
            </AutoSaveForm>
          ))}
        </div>

        <form
          action={adminCreateUser}
          className="mt-4 flex flex-wrap items-center gap-2 rounded-xl border border-dashed border-line p-3"
        >
          <Plus className="h-4 w-4 text-neutral-300" />
          <input name="name" required placeholder="Full name" className="input w-40 py-1.5 text-xs" />
          <input name="email" required type="email" placeholder="email@klypup.com" className="input w-52 py-1.5 text-xs" />
          <input
            name="password"
            required
            type="password"
            minLength={8}
            placeholder="Initial password (min 8)"
            autoComplete="new-password"
            className="input w-44 py-1.5 text-xs"
          />
          <input name="roleTitle" placeholder="Role title" className="input w-36 py-1.5 text-xs" />
          <select name="managerId" defaultValue={me.user.id} className="input w-40 py-1.5 text-xs">
            <option value="">— No manager —</option>
            {users.map((m) => (
              <option key={m.id} value={m.id}>
                reports to {m.name}
              </option>
            ))}
          </select>
          <button className="btn-primary px-3 py-1.5 text-xs">Add person</button>
        </form>
      </Card>

      <Card className="card-pad mt-4">
        <h3 className="section-title mb-3">Projects</h3>
        <ul className="flex flex-wrap gap-2">
          {projects.map((p) => (
            <li key={p.id} className="flex items-center gap-2 rounded-lg border border-line px-3 py-1.5 text-sm">
              {p.name}
              <form action={adminDeleteProject}>
                <input type="hidden" name="projectId" value={p.id} />
                <button className="text-neutral-300 hover:text-rose-500" title="Delete project">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </form>
            </li>
          ))}
        </ul>
        <form action={adminCreateProject} className="mt-3 flex flex-wrap gap-2">
          <input name="name" required placeholder="New project name" className="input w-56 py-1.5 text-xs" />
          <input name="description" placeholder="Description (optional)" className="input w-72 py-1.5 text-xs" />
          <button className="btn-ghost px-3 py-1.5 text-xs">
            <Plus className="h-3.5 w-3.5" /> Add project
          </button>
        </form>
      </Card>
    </>
  );
}
