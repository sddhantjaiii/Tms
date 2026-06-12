"use server";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

const s = (v: FormDataEntryValue | null) => {
  const x = String(v ?? "").trim();
  return x.length ? x : null;
};

export async function createGoal(formData: FormData) {
  const title = s(formData.get("title"));
  if (!title) return;
  await api("/api/goals", {
    method: "POST",
    body: JSON.stringify({
      title,
      description: s(formData.get("description")),
      targetDate: s(formData.get("targetDate")),
    }),
  });
  revalidatePath("/goals");
}

export async function updateGoal(formData: FormData) {
  const id = String(formData.get("id"));
  const body: Record<string, unknown> = {};
  for (const k of ["title", "description", "targetDate", "status"] as const) {
    if (formData.has(k)) body[k] = s(formData.get(k));
  }
  await api(`/api/goals/${id}`, { method: "PATCH", body: JSON.stringify(body) });
  revalidatePath("/goals");
}

export async function checkinGoal(formData: FormData) {
  const id = String(formData.get("id"));
  await api(`/api/goals/${id}/checkin`, {
    method: "POST",
    body: JSON.stringify({
      progressPct: parseInt(String(formData.get("progressPct")), 10) || 0,
      note: s(formData.get("note")),
    }),
  });
  revalidatePath("/goals");
}

export async function createAgentKey(formData: FormData) {
  const res = await api<{ id: string; key: string }>("/api/agent-keys", {
    method: "POST",
    body: JSON.stringify({ label: s(formData.get("label")) }),
  });
  revalidatePath("/integrations");
  return res;
}

export async function deleteAgentKey(formData: FormData) {
  const id = String(formData.get("id"));
  await api(`/api/agent-keys/${id}`, { method: "DELETE" });
  revalidatePath("/integrations");
}
