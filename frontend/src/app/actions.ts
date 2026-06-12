"use server";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

function revalidateAll() {
  for (const p of ["/", "/tracker", "/tasks", "/standups", "/team", "/assistant", "/audit"]) {
    revalidatePath(p);
  }
}
const s = (v: FormDataEntryValue | null) => {
  const x = String(v ?? "").trim();
  return x.length ? x : null;
};

export async function upsertStandup(formData: FormData) {
  await api("/api/standups", {
    method: "PUT",
    body: JSON.stringify({
      userId: s(formData.get("userId")), date: String(formData.get("date")),
      kind: String(formData.get("kind")), yesterday: s(formData.get("yesterday")),
      today: s(formData.get("today")), blockers: s(formData.get("blockers")),
    }),
  });
  revalidateAll();
}

export async function createTask(formData: FormData) {
  const title = s(formData.get("title"));
  if (!title) return;
  await api("/api/tasks", {
    method: "POST",
    body: JSON.stringify({
      userId: s(formData.get("userId")), title,
      month: s(formData.get("month")), projectId: s(formData.get("projectId")),
      startDate: s(formData.get("startDate")), endDate: s(formData.get("endDate")),
    }),
  });
  revalidateAll();
}

export async function updateTask(formData: FormData) {
  const body: Record<string, unknown> = {};
  for (const key of ["title", "status", "weeklyUpdate", "blockers", "startDate", "endDate"] as const) {
    if (formData.has(key)) body[key] = s(formData.get(key));
  }
  if (formData.has("percentComplete")) {
    body.percentComplete = parseInt(String(formData.get("percentComplete")), 10) || 0;
  }
  for (const key of ["estimateHours", "actualHours"] as const) {
    if (formData.has(key)) {
      const raw = String(formData.get(key) ?? "").trim();
      body[key] = raw.length ? parseFloat(raw) : null;
    }
  }
  await api(`/api/tasks/${formData.get("taskId")}`, {
    method: "PATCH", body: JSON.stringify(body),
  });
  revalidateAll();
}

export async function updateManagerComment(formData: FormData) {
  await api(`/api/tasks/${formData.get("taskId")}/comment`, {
    method: "PATCH",
    body: JSON.stringify({ managerComments: s(formData.get("managerComments")) }),
  });
  revalidateAll();
}

export async function deleteTask(formData: FormData) {
  await api(`/api/tasks/${formData.get("taskId")}`, { method: "DELETE" });
  revalidateAll();
}

export async function upsertMonthlyReview(formData: FormData) {
  await api("/api/reviews", {
    method: "PUT",
    body: JSON.stringify({
      userId: String(formData.get("userId")), month: String(formData.get("month")),
      project: s(formData.get("project")), coreTasks: s(formData.get("coreTasks")),
      allocationPct: parseInt(String(formData.get("allocationPct")), 10) || 100,
      status: s(formData.get("status")) ?? "On Track",
      tasksPlanned: parseInt(String(formData.get("tasksPlanned")), 10) || 0,
      tasksCompleted: parseInt(String(formData.get("tasksCompleted")), 10) || 0,
      perfScore: s(formData.get("perfScore")) ? Number(formData.get("perfScore")) : null,
      remarks: s(formData.get("remarks")),
    }),
  });
  revalidateAll();
}

export async function copyTrackerFromPreviousMonth(formData: FormData) {
  await api("/api/reviews/copy", {
    method: "POST", body: JSON.stringify({ month: String(formData.get("month")) }),
  });
  revalidateAll();
}

export async function changeOwnPassword(formData: FormData) {
  await api("/api/me/password", {
    method: "POST",
    body: JSON.stringify({
      currentPassword: String(formData.get("currentPassword") ?? ""),
      newPassword: String(formData.get("newPassword") ?? ""),
    }),
  });
  revalidatePath("/team");
}
