import { cache } from "react";
import { redirect } from "next/navigation";
import { sql, inArray, eq, asc } from "drizzle-orm";
import { auth } from "@/auth";
import { db, schema } from "@/db";
import type { User } from "@/db/schema";

/**
 * RBAC model: visibility flows down the management chain.
 * - You always see yourself.
 * - A manager sees their entire subtree (reports, reports-of-reports, …).
 *   So the CEO (top of chain) sees everyone; the CTO sees the AI lead AND
 *   everyone under the AI lead, etc.
 * - Admins see and manage everything regardless of chain position.
 */

export const getCurrentUser = cache(async (): Promise<User> => {
  const session = await auth();
  if (!session?.user?.id) redirect("/login");
  if (session.authError === "NotProvisioned") redirect("/login?error=not-provisioned");
  const user = await db.query.users.findFirst({
    where: eq(schema.users.id, session.user.id),
  });
  if (!user) redirect("/login?error=not-provisioned");
  if (!user.active) redirect("/login?error=deactivated");
  return user;
});

export const getVisibleUserIds = cache(async (viewer?: User): Promise<string[]> => {
  const me = viewer ?? (await getCurrentUser());
  if (me.isAdmin) {
    const rows = await db.select({ id: schema.users.id }).from(schema.users);
    return rows.map((r) => r.id);
  }
  const result = await db.execute(sql`
    WITH RECURSIVE subtree AS (
      SELECT id FROM users WHERE id = ${me.id}
      UNION ALL
      SELECT u.id FROM users u JOIN subtree s ON u.manager_id = s.id
    )
    SELECT id FROM subtree
  `);
  return (result.rows as { id: string }[]).map((r) => r.id);
});

/** Visible, active users with project + manager info, ordered by name. */
export const getVisibleUsers = cache(async (viewer?: User) => {
  const ids = await getVisibleUserIds(viewer);
  if (ids.length === 0) return [];
  return db.query.users.findMany({
    where: inArray(schema.users.id, ids),
    with: { project: true, manager: true },
    orderBy: [asc(schema.users.name)],
  });
});

/** True if actor may edit/manage target's data (manager-of or admin). */
export async function canManage(actor: User, targetUserId: string): Promise<boolean> {
  if (actor.isAdmin) return true;
  if (actor.id === targetUserId) return false;
  const ids = await getVisibleUserIds(actor);
  return ids.includes(targetUserId);
}

/** True if actor may view target's data (self, manager-of, or admin). */
export async function canView(actor: User, targetUserId: string): Promise<boolean> {
  if (actor.isAdmin || actor.id === targetUserId) return true;
  const ids = await getVisibleUserIds(actor);
  return ids.includes(targetUserId);
}

export async function requireAdmin(): Promise<User> {
  const me = await getCurrentUser();
  if (!me.isAdmin) redirect("/");
  return me;
}

/** Does the viewer manage anyone? (controls manager-only UI affordances) */
export const isManager = cache(async (viewer?: User): Promise<boolean> => {
  const me = viewer ?? (await getCurrentUser());
  if (me.isAdmin) return true;
  const ids = await getVisibleUserIds(me);
  return ids.length > 1;
});
