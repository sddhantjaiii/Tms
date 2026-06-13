"use server";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";
import type { ApiReviewDraft, ApiNotifyStatus } from "@/lib/types";

export async function refreshBrief(formData: FormData) {
  const kind = String(formData.get("kind") ?? "morning");
  await api(`/api/brief/refresh?kind=${encodeURIComponent(kind)}`, { method: "POST" });
  revalidatePath("/");
}

export async function generateRollup(formData: FormData) {
  const date = String(formData.get("date") ?? "");
  const kind = String(formData.get("kind") ?? "evening");
  const qs = new URLSearchParams();
  if (date) qs.set("date", date);
  qs.set("kind", kind);
  await api(`/api/rollups/generate?${qs.toString()}`, { method: "POST" });
  revalidatePath("/rollups");
}

export async function approveRollup(formData: FormData) {
  const id = String(formData.get("id"));
  const summaryMd = formData.get("summaryMd");
  await api(`/api/rollups/${id}/approve`, {
    method: "POST",
    body: JSON.stringify({ summaryMd: summaryMd != null ? String(summaryMd) : null }),
  });
  revalidatePath("/rollups");
}

export async function recomputeUtilization(formData: FormData) {
  const userId = String(formData.get("userId"));
  const date = String(formData.get("date") ?? "");
  const qs = new URLSearchParams({ userId });
  if (date) qs.set("date", date);
  await api(`/api/utilization/recompute?${qs.toString()}`, { method: "POST" });
  revalidatePath("/tracker");
}

export async function draftReview(formData: FormData): Promise<ApiReviewDraft> {
  const userId = String(formData.get("userId"));
  const month = String(formData.get("month") ?? "");
  const qs = new URLSearchParams({ userId });
  if (month) qs.set("month", month);
  return api<ApiReviewDraft>(`/api/reviews/draft?${qs.toString()}`, { method: "POST" });
}

export async function testNotify(): Promise<ApiNotifyStatus> {
  return api<ApiNotifyStatus>("/api/notify/test", { method: "POST" });
}
