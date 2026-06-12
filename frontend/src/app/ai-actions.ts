"use server";
import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";

function revalidateAll() {
  for (const p of ["/", "/tracker", "/tasks", "/standups", "/assistant", "/audit"]) {
    revalidatePath(p);
  }
}

export async function processPastedTranscript(
  formData: FormData
): Promise<{ ok: true; transcriptId: string; proposalCount: number } | { error: string }> {
  try {
    const result = await api<{ ok: true; transcriptId: string; proposalCount: number }>(
      "/api/assistant/transcripts",
      { method: "POST", body: formData }
    );
    revalidateAll();
    return result;
  } catch (e) {
    return { error: e instanceof Error ? e.message : "Processing failed" };
  }
}

export async function listTeamsTranscripts(days: number): Promise<{ items: unknown[]; error?: string }> {
  try {
    return await api<{ items: unknown[]; error?: string }>(`/api/assistant/teams?days=${days}`);
  } catch (e) {
    return { items: [], error: e instanceof Error ? e.message : "Failed to list transcripts" };
  }
}

export async function importTeamsTranscript(_input: {
  meetingId: string;
  transcriptId: string;
  subject: string;
  date: string;
  kind: "morning" | "evening" | "other";
}): Promise<never> {
  throw new Error("Teams import returns with the Integrations panel (Phase 2)");
}

export async function approveProposal(formData: FormData) {
  const id = String(formData.get("proposalId"));
  await api(`/api/assistant/proposals/${id}/approve`, { method: "POST" });
  revalidateAll();
}

export async function rejectProposal(formData: FormData) {
  const id = String(formData.get("proposalId"));
  await api(`/api/assistant/proposals/${id}/reject`, { method: "POST" });
  revalidateAll();
}

export async function reassignProposal(formData: FormData) {
  const id = String(formData.get("proposalId"));
  const userId = String(formData.get("userId"));
  if (!userId) return;
  await api(`/api/assistant/proposals/${id}/reassign`, {
    method: "POST",
    body: JSON.stringify({ userId }),
  });
  revalidateAll();
}

export async function approveAllForTranscript(formData: FormData) {
  const transcriptId = String(formData.get("transcriptId"));
  await api(`/api/assistant/transcripts/${transcriptId}/approve-all`, { method: "POST" });
  revalidateAll();
}

export async function generateTeamDigest(): Promise<{ text?: string; error?: string }> {
  try {
    return await api<{ text: string }>("/api/assistant/digest", { method: "POST" });
  } catch (e) {
    return { error: e instanceof Error ? e.message : "Digest generation failed" };
  }
}

export async function importMeeting(formData: FormData) {
  try {
    return await api<{ meetingId: string; classification: string; proposalCount: number }>(
      "/api/meetings/import", { method: "POST", body: formData });
  } catch (e) {
    return { error: e instanceof Error ? e.message : String(e) };
  } finally {
    for (const p of ["/calendar", "/assistant"]) revalidatePath(p);
  }
}

export async function createNote(formData: FormData) {
  await api("/api/notes", {
    method: "POST",
    body: JSON.stringify({
      subjectId: String(formData.get("subjectId")),
      body: String(formData.get("body") ?? ""),
      sharedWithManager: formData.get("sharedWithManager") === "on",
    }),
  });
  revalidatePath(`/team/${formData.get("subjectId")}`);
}

export async function deleteNote(formData: FormData) {
  await api(`/api/notes/${formData.get("noteId")}`, { method: "DELETE" });
  revalidatePath(`/team/${formData.get("subjectId")}`);
}
