"use server";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

function revalidateAll() {
  for (const p of ["/", "/team", "/admin", "/tracker", "/standups", "/tasks"]) revalidatePath(p);
}

export type AdminActionResult = { ok: true; message?: string } | { ok: false; error: string };

export async function adminUpdateUser(formData: FormData): Promise<AdminActionResult> {
  const userId = String(formData.get("userId"));
  const body: Record<string, unknown> = {};

  if (formData.has("name")) body.name = String(formData.get("name") ?? "").trim() || null;
  if (formData.has("email")) body.email = String(formData.get("email") ?? "").trim().toLowerCase() || null;
  if (formData.has("roleTitle")) body.roleTitle = String(formData.get("roleTitle") ?? "").trim() || "Team Member";
  if (formData.has("managerId")) body.managerId = String(formData.get("managerId") ?? "").trim() || null;
  if (formData.has("projectId")) body.projectId = String(formData.get("projectId") ?? "").trim() || null;
  if (formData.has("allocationPct")) body.allocationPct = parseInt(String(formData.get("allocationPct")), 10);
  if (formData.has("isAdmin")) body.isAdmin = formData.get("isAdmin") === "on";
  if (formData.has("active")) body.active = formData.get("active") === "on";
  if (formData.has("newPassword")) {
    const pw = String(formData.get("newPassword") ?? "").trim();
    if (pw) body.newPassword = pw;
  }

  if (Object.keys(body).length === 0) return { ok: true };

  try {
    const res = await api<{ ok: boolean; passwordChanged?: boolean }>(`/api/admin/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
    revalidateAll();
    return res.passwordChanged ? { ok: true, message: "Password updated" } : { ok: true };
  } catch (e) {
    return { ok: false, error: e instanceof Error ? e.message : "Couldn't save — please try again" };
  }
}

export async function adminCreateUser(formData: FormData) {
  const name = String(formData.get("name") ?? "").trim();
  const email = String(formData.get("email") ?? "").trim().toLowerCase();
  if (!name || !email) return;
  await api("/api/admin/users", {
    method: "POST",
    body: JSON.stringify({
      name,
      email,
      password: String(formData.get("password") ?? "").trim() || undefined,
      roleTitle: String(formData.get("roleTitle") ?? "").trim() || undefined,
      managerId: String(formData.get("managerId") ?? "").trim() || undefined,
      projectId: String(formData.get("projectId") ?? "").trim() || undefined,
    }),
  });
  revalidateAll();
}

export async function adminCreateProject(formData: FormData) {
  const name = String(formData.get("name") ?? "").trim();
  if (!name) return;
  await api("/api/admin/projects", {
    method: "POST",
    body: JSON.stringify({
      name,
      description: String(formData.get("description") ?? "").trim() || undefined,
    }),
  });
  revalidateAll();
}

export async function adminDeleteProject(formData: FormData) {
  const id = String(formData.get("projectId"));
  await api(`/api/admin/projects/${id}`, { method: "DELETE" });
  revalidateAll();
}
