"use server";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

export async function submitFeedback(formData: FormData) {
  const ratingsRaw = formData.get("ratings");
  const ratings = ratingsRaw ? JSON.parse(String(ratingsRaw)) : null;
  await api("/api/feedback", {
    method: "POST",
    body: JSON.stringify({
      toUserId: String(formData.get("toUserId")),
      projectId: String(formData.get("projectId") ?? "") || null,
      type: String(formData.get("type")),
      ratings,
      body: String(formData.get("body") ?? "") || null,
      anonymous: formData.get("anonymous") === "on",
    }),
  });
  revalidatePath("/feedback");
}

export async function requestFeedback(formData: FormData) {
  await api("/api/feedback/requests", {
    method: "POST",
    body: JSON.stringify({
      targetId: String(formData.get("targetId")),
      kind: String(formData.get("kind")),
      cycleLabel: String(formData.get("cycleLabel")),
      dueDate: String(formData.get("dueDate") ?? "") || null,
    }),
  });
  revalidatePath("/feedback");
}

export async function updateRequest(formData: FormData) {
  const id = String(formData.get("id"));
  await api(`/api/feedback/requests/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ status: String(formData.get("status")) }),
  });
  revalidatePath("/feedback");
}
