"use server";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

export async function createAward(formData: FormData) {
  await api("/api/awards", {
    method: "POST",
    body: JSON.stringify({
      toUserId: String(formData.get("toUserId")),
      valueId: String(formData.get("valueId")),
      note: String(formData.get("note") ?? "") || null,
      visibility: String(formData.get("visibility") ?? "public"),
    }),
  });
  revalidatePath("/recognition");
}

export async function decideAward(formData: FormData) {
  const id = String(formData.get("id"));
  await api(`/api/awards/${id}/decision`, {
    method: "POST",
    body: JSON.stringify({ approve: formData.get("approve") === "true" }),
  });
  revalidatePath("/recognition");
}

export async function createValue(formData: FormData) {
  await api("/api/values", {
    method: "POST",
    body: JSON.stringify({
      key: String(formData.get("key")),
      label: String(formData.get("label")),
      icon: String(formData.get("icon")),
      colorClass: String(formData.get("colorClass")),
      tier: String(formData.get("tier") ?? "standard"),
      sortOrder: Number(formData.get("sortOrder") ?? 0),
      active: formData.get("active") !== "false",
    }),
  });
  revalidatePath("/recognition");
}

export async function updateValue(formData: FormData) {
  const id = String(formData.get("id"));
  const body: Record<string, unknown> = {};
  for (const k of ["label", "icon", "colorClass", "tier"]) {
    if (formData.get(k) !== null) body[k] = String(formData.get(k));
  }
  if (formData.get("sortOrder") !== null) body.sortOrder = Number(formData.get("sortOrder"));
  if (formData.get("active") !== null) body.active = formData.get("active") !== "false";
  await api(`/api/values/${id}`, { method: "PATCH", body: JSON.stringify(body) });
  revalidatePath("/recognition");
}

export async function deleteValue(formData: FormData) {
  const id = String(formData.get("id"));
  await api(`/api/values/${id}`, { method: "DELETE" });
  revalidatePath("/recognition");
}
