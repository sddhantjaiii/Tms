"use server";

import { revalidatePath } from "next/cache";
import { eq } from "drizzle-orm";
import bcrypt from "bcryptjs";
import { db, schema } from "@/db";
import { requireAdmin } from "@/lib/rbac";
import { logAudit } from "@/lib/audit";

function str(v: FormDataEntryValue | null): string | null {
  const s = String(v ?? "").trim();
  return s.length ? s : null;
}

function revalidateAll() {
  for (const p of ["/", "/team", "/admin", "/tracker", "/standups", "/tasks"]) revalidatePath(p);
}

/** Walk up from managerId; reject if we ever reach userId (cycle). */
async function wouldCreateCycle(userId: string, managerId: string | null): Promise<boolean> {
  let current = managerId;
  let hops = 0;
  while (current && hops < 50) {
    if (current === userId) return true;
    const row = await db.query.users.findFirst({
      where: eq(schema.users.id, current),
      columns: { managerId: true },
    });
    current = row?.managerId ?? null;
    hops++;
  }
  return false;
}

export type AdminActionResult = { ok: true; message?: string } | { ok: false; error: string };

/**
 * Partial update: only the fields present in formData are written, so the
 * auto-save UI can submit a single changed field without clobbering the rest
 * of the row (or half-typed values elsewhere in it).
 */
export async function adminUpdateUser(formData: FormData): Promise<AdminActionResult> {
  const me = await requireAdmin();
  const userId = String(formData.get("userId"));
  const updates: Partial<typeof schema.users.$inferInsert> = {};

  if (formData.has("name")) {
    const name = str(formData.get("name"));
    if (!name) return { ok: false, error: "Name can't be empty" };
    updates.name = name;
  }
  if (formData.has("email")) {
    const email = str(formData.get("email"))?.toLowerCase();
    if (!email) return { ok: false, error: "Email can't be empty" };
    updates.email = email;
  }
  if (formData.has("roleTitle")) {
    updates.roleTitle = str(formData.get("roleTitle")) ?? "Team Member";
  }
  if (formData.has("managerId")) {
    const managerId = str(formData.get("managerId"));
    if (managerId && (await wouldCreateCycle(userId, managerId))) {
      return { ok: false, error: "That manager assignment would create a reporting cycle" };
    }
    updates.managerId = managerId;
  }
  if (formData.has("projectId")) {
    updates.projectId = str(formData.get("projectId"));
  }
  if (formData.has("allocationPct")) {
    const pct = parseInt(String(formData.get("allocationPct")), 10);
    if (Number.isNaN(pct) || pct < 0 || pct > 100) {
      return { ok: false, error: "Allocation must be between 0 and 100" };
    }
    updates.allocationPct = pct;
  }
  if (formData.has("isAdmin")) updates.isAdmin = formData.get("isAdmin") === "on";
  if (formData.has("active")) updates.active = formData.get("active") === "on";
  if (userId === me.id && (updates.isAdmin === false || updates.active === false)) {
    return { ok: false, error: "You can't remove your own admin access or deactivate yourself" };
  }

  let passwordChanged = false;
  if (formData.has("newPassword")) {
    const newPassword = String(formData.get("newPassword") ?? "");
    if (newPassword) {
      if (newPassword.length < 8) {
        return { ok: false, error: "Password must be at least 8 characters" };
      }
      updates.passwordHash = await bcrypt.hash(newPassword, 10);
      passwordChanged = true;
    }
  }

  if (Object.keys(updates).length === 0) return { ok: true };

  try {
    await db.update(schema.users).set(updates).where(eq(schema.users.id, userId));
  } catch (e) {
    if (e instanceof Error && /unique|duplicate/i.test(e.message)) {
      return { ok: false, error: "That email is already in use" };
    }
    return { ok: false, error: "Couldn't save — please try again" };
  }

  await logAudit({
    actor: me,
    action: passwordChanged ? "user.update+password_reset" : "user.update",
    entity: "user",
    entityId: userId,
  });
  revalidateAll();
  return passwordChanged ? { ok: true, message: "Password updated" } : { ok: true };
}

export async function adminCreateUser(formData: FormData) {
  const me = await requireAdmin();
  const name = str(formData.get("name"));
  const email = str(formData.get("email"))?.toLowerCase();
  if (!name || !email) return;
  const password = String(formData.get("password") ?? "");
  if (password && password.length < 8) throw new Error("Password must be at least 8 characters");
  const [u] = await db
    .insert(schema.users)
    .values({
      name,
      email,
      passwordHash: password ? await bcrypt.hash(password, 10) : null,
      roleTitle: str(formData.get("roleTitle")) ?? "Team Member",
      managerId: str(formData.get("managerId")),
      projectId: str(formData.get("projectId")),
    })
    .onConflictDoNothing()
    .returning();
  if (u) await logAudit({ actor: me, action: "user.create", entity: "user", entityId: u.id, detail: { email } });
  revalidateAll();
}

export async function adminCreateProject(formData: FormData) {
  const me = await requireAdmin();
  const name = str(formData.get("name"));
  if (!name) return;
  await db
    .insert(schema.projects)
    .values({ name, description: str(formData.get("description")) })
    .onConflictDoNothing();
  await logAudit({ actor: me, action: "project.create", entity: "project", detail: { name } });
  revalidateAll();
}

export async function adminDeleteProject(formData: FormData) {
  const me = await requireAdmin();
  const id = String(formData.get("projectId"));
  await db.delete(schema.projects).where(eq(schema.projects.id, id));
  await logAudit({ actor: me, action: "project.delete", entity: "project", entityId: id });
  revalidateAll();
}
