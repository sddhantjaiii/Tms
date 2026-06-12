"use server";

import { revalidatePath } from "next/cache";
import { and, eq, inArray } from "drizzle-orm";
import bcrypt from "bcryptjs";
import { db, schema } from "@/db";
import { getCurrentUser, canManage, getVisibleUserIds } from "@/lib/rbac";
import { logAudit } from "@/lib/audit";
import { monthKey, shiftMonth } from "@/lib/utils";

function clampInt(v: FormDataEntryValue | null, min: number, max: number, fallback = 0) {
  const n = parseInt(String(v ?? ""), 10);
  if (Number.isNaN(n)) return fallback;
  return Math.max(min, Math.min(max, n));
}

function str(v: FormDataEntryValue | null): string | null {
  const s = String(v ?? "").trim();
  return s.length ? s : null;
}

function revalidateAll() {
  for (const p of ["/", "/tracker", "/tasks", "/standups", "/team", "/assistant", "/audit"]) {
    revalidatePath(p);
  }
}

// ---------------- Account ----------------

export async function changeOwnPassword(formData: FormData) {
  const me = await getCurrentUser();
  const current = String(formData.get("currentPassword") ?? "");
  const next = String(formData.get("newPassword") ?? "");
  if (next.length < 8) throw new Error("New password must be at least 8 characters");
  const row = await db.query.users.findFirst({ where: eq(schema.users.id, me.id) });
  if (!row?.passwordHash || !(await bcrypt.compare(current, row.passwordHash))) {
    throw new Error("Current password is incorrect");
  }
  await db
    .update(schema.users)
    .set({ passwordHash: await bcrypt.hash(next, 10) })
    .where(eq(schema.users.id, me.id));
  await logAudit({ actor: me, action: "user.password_change", entity: "user", entityId: me.id });
  revalidatePath("/team");
}

// ---------------- Standups ----------------

export async function upsertStandup(formData: FormData) {
  const me = await getCurrentUser();
  const targetId = String(formData.get("userId") || me.id);
  if (targetId !== me.id && !(await canManage(me, targetId))) {
    throw new Error("Not allowed to edit this member's standup");
  }
  const date = String(formData.get("date"));
  const kind = String(formData.get("kind")) === "evening" ? "evening" : "morning";
  const values = {
    userId: targetId,
    date,
    kind,
    yesterday: str(formData.get("yesterday")),
    today: str(formData.get("today")),
    blockers: str(formData.get("blockers")),
    source: "manual" as const,
    updatedAt: new Date(),
  };
  await db
    .insert(schema.standups)
    .values(values)
    .onConflictDoUpdate({
      target: [schema.standups.userId, schema.standups.date, schema.standups.kind],
      set: {
        yesterday: values.yesterday,
        today: values.today,
        blockers: values.blockers,
        updatedAt: new Date(),
      },
    });
  await logAudit({
    actor: me,
    action: "standup.upsert",
    entity: "standup",
    entityId: `${targetId}/${date}/${kind}`,
  });
  revalidateAll();
}

// ---------------- Tasks ----------------

async function assertTaskAccess(taskId: string, opts?: { managerOnly?: boolean }) {
  const me = await getCurrentUser();
  const task = await db.query.tasks.findFirst({ where: eq(schema.tasks.id, taskId) });
  if (!task) throw new Error("Task not found");
  const isSelf = task.userId === me.id;
  const manages = await canManage(me, task.userId);
  if (opts?.managerOnly) {
    if (!manages) throw new Error("Manager access required");
  } else if (!isSelf && !manages) {
    throw new Error("Not allowed");
  }
  return { me, task };
}

export async function createTask(formData: FormData) {
  const me = await getCurrentUser();
  const targetId = String(formData.get("userId") || me.id);
  if (targetId !== me.id && !(await canManage(me, targetId))) throw new Error("Not allowed");
  const title = str(formData.get("title"));
  if (!title) return;
  const projectId = str(formData.get("projectId"));
  const [task] = await db
    .insert(schema.tasks)
    .values({
      userId: targetId,
      title,
      month: String(formData.get("month") || monthKey()),
      status: "Not Started",
      projectId: projectId || null,
      startDate: str(formData.get("startDate")),
      endDate: str(formData.get("endDate")),
    })
    .returning();
  await logAudit({ actor: me, action: "task.create", entity: "task", entityId: task.id, detail: { title } });
  revalidateAll();
}

export async function updateTask(formData: FormData) {
  const taskId = String(formData.get("taskId"));
  const { me, task } = await assertTaskAccess(taskId);
  const status = str(formData.get("status"));
  const updates = {
    title: str(formData.get("title")) ?? task.title,
    status: status ?? task.status,
    percentComplete:
      status === "Done" ? 100 : clampInt(formData.get("percentComplete"), 0, 100, task.percentComplete),
    weeklyUpdate: str(formData.get("weeklyUpdate")),
    blockers: str(formData.get("blockers")),
    startDate: str(formData.get("startDate")),
    endDate: str(formData.get("endDate")),
    updatedAt: new Date(),
  };
  await db.update(schema.tasks).set(updates).where(eq(schema.tasks.id, taskId));
  await logAudit({
    actor: me,
    action: "task.update",
    entity: "task",
    entityId: taskId,
    detail: { before: { status: task.status, pct: task.percentComplete }, after: { status: updates.status, pct: updates.percentComplete } },
  });
  revalidateAll();
}

export async function updateManagerComment(formData: FormData) {
  const taskId = String(formData.get("taskId"));
  const { me } = await assertTaskAccess(taskId, { managerOnly: true });
  await db
    .update(schema.tasks)
    .set({ managerComments: str(formData.get("managerComments")), updatedAt: new Date() })
    .where(eq(schema.tasks.id, taskId));
  await logAudit({ actor: me, action: "task.comment", entity: "task", entityId: taskId });
  revalidateAll();
}

export async function deleteTask(formData: FormData) {
  const taskId = String(formData.get("taskId"));
  const { me, task } = await assertTaskAccess(taskId);
  await db.delete(schema.tasks).where(eq(schema.tasks.id, taskId));
  await logAudit({ actor: me, action: "task.delete", entity: "task", entityId: taskId, detail: { title: task.title } });
  revalidateAll();
}

// ---------------- Monthly reviews (manager-only) ----------------

export async function upsertMonthlyReview(formData: FormData) {
  const me = await getCurrentUser();
  const targetId = String(formData.get("userId"));
  if (!(await canManage(me, targetId))) throw new Error("Manager access required");
  const month = String(formData.get("month"));
  const score = str(formData.get("perfScore"));
  const values = {
    userId: targetId,
    month,
    project: str(formData.get("project")),
    coreTasks: str(formData.get("coreTasks")),
    allocationPct: clampInt(formData.get("allocationPct"), 0, 100, 100),
    status: str(formData.get("status")) ?? "On Track",
    tasksPlanned: clampInt(formData.get("tasksPlanned"), 0, 1000),
    tasksCompleted: clampInt(formData.get("tasksCompleted"), 0, 1000),
    perfScore: score ? String(Math.max(1, Math.min(5, Number(score)))) : null,
    remarks: str(formData.get("remarks")),
    updatedAt: new Date(),
  };
  await db
    .insert(schema.monthlyReviews)
    .values(values)
    .onConflictDoUpdate({
      target: [schema.monthlyReviews.userId, schema.monthlyReviews.month],
      set: { ...values },
    });
  await logAudit({
    actor: me,
    action: "review.upsert",
    entity: "monthly_review",
    entityId: `${targetId}/${month}`,
    detail: { status: values.status, score: values.perfScore },
  });
  revalidateAll();
}

/** Start a new month: copy structure (project/core tasks/allocation) from previous month. */
export async function copyTrackerFromPreviousMonth(formData: FormData) {
  const me = await getCurrentUser();
  const month = String(formData.get("month"));
  const prev = shiftMonth(month, -1);
  const visible = await getVisibleUserIds(me);
  if (visible.length <= 1 && !me.isAdmin) throw new Error("Manager access required");

  const prevRows = await db.query.monthlyReviews.findMany({
    where: and(eq(schema.monthlyReviews.month, prev), inArray(schema.monthlyReviews.userId, visible)),
  });
  const existing = await db.query.monthlyReviews.findMany({
    where: and(eq(schema.monthlyReviews.month, month), inArray(schema.monthlyReviews.userId, visible)),
  });
  const have = new Set(existing.map((r) => r.userId));
  const toInsert = prevRows
    .filter((r) => !have.has(r.userId))
    .map((r) => ({
      userId: r.userId,
      month,
      project: r.project,
      coreTasks: r.coreTasks,
      allocationPct: r.allocationPct,
      status: "On Track",
      tasksPlanned: 0,
      tasksCompleted: 0,
      perfScore: null,
      remarks: null,
    }));
  if (toInsert.length) {
    await db.insert(schema.monthlyReviews).values(toInsert);
    await logAudit({
      actor: me,
      action: "review.copy_month",
      entity: "monthly_review",
      entityId: month,
      detail: { copied: toInsert.length, from: prev },
    });
  }
  revalidateAll();
}
