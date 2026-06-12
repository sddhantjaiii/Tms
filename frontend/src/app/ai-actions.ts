"use server";

import { revalidatePath } from "next/cache";
import { and, desc, eq, gte, inArray } from "drizzle-orm";
import { auth } from "@/auth";
import { db, schema } from "@/db";
import { getCurrentUser, getVisibleUsers, getVisibleUserIds, isManager, canManage } from "@/lib/rbac";
import { logAudit } from "@/lib/audit";
import { extractFromTranscript } from "@/lib/ai";
import { generateDigest } from "@/lib/ai";
import { listRecentTranscripts, fetchTranscriptText, vttToText } from "@/lib/graph";
import { monthKey, shiftDate, todayKey } from "@/lib/utils";
import type { ProposalPayload, User } from "@/db/schema";

function revalidateAll() {
  for (const p of ["/", "/tracker", "/tasks", "/standups", "/assistant", "/audit"]) {
    revalidatePath(p);
  }
}

/** Fuzzy-match a transcript speaker name to a team member. */
function matchUser(
  name: string,
  members: { id: string; name: string }[]
): string | null {
  const n = name.trim().toLowerCase();
  if (!n) return null;
  const exact = members.find((m) => m.name.toLowerCase() === n);
  if (exact) return exact.id;
  const contains = members.find(
    (m) => m.name.toLowerCase().includes(n) || n.includes(m.name.toLowerCase())
  );
  if (contains) return contains.id;
  const first = members.find((m) => m.name.toLowerCase().split(/\s+/)[0] === n.split(/\s+/)[0]);
  return first?.id ?? null;
}

// ---------------- Teams (Microsoft Graph) ----------------

export async function listTeamsTranscripts(days: number) {
  await getCurrentUser();
  if (!(await isManager())) throw new Error("Manager access required");
  const session = await auth();
  if (!session?.accessToken) {
    return {
      error:
        "Auto-fetch from Teams needs Microsoft sign-in, which isn't enabled yet. Use the Paste / upload tab — same AI parsing, just copy the transcript from Teams (… → Recap → Transcript) or upload the .vtt file." as string,
      items: [],
    };
  }
  try {
    const items = await listRecentTranscripts(session.accessToken, days);
    return { items, error: items.length ? undefined : "No Teams transcripts found in this window. Make sure transcription was ON during the meeting." };
  } catch (e) {
    return {
      items: [],
      error:
        "Couldn't list Teams transcripts. Usually this means the OnlineMeetingTranscript.Read.All permission hasn't been admin-consented yet. Details: " +
        (e instanceof Error ? e.message : String(e)),
    };
  }
}

export async function importTeamsTranscript(input: {
  meetingId: string;
  transcriptId: string;
  subject: string;
  date: string; // YYYY-MM-DD
  kind: "morning" | "evening" | "other";
}) {
  const me = await getCurrentUser();
  if (!(await isManager(me))) throw new Error("Manager access required");
  const session = await auth();
  if (!session?.accessToken) throw new Error("No Microsoft access token. Sign out and back in.");
  const text = await fetchTranscriptText(session.accessToken, input.meetingId, input.transcriptId);
  return processTranscriptCore({
    me,
    rawText: text,
    kind: input.kind,
    meetingDate: input.date,
    subject: input.subject,
    source: "teams",
  });
}

// ---------------- Paste / upload ----------------

export async function processPastedTranscript(formData: FormData) {
  const me = await getCurrentUser();
  if (!(await isManager(me))) throw new Error("Manager access required");

  let raw = String(formData.get("rawText") ?? "").trim();
  const file = formData.get("file");
  if (!raw && file instanceof File && file.size > 0) {
    raw = await file.text();
  }
  if (!raw) return { error: "Paste a transcript or attach a .vtt/.txt file." };
  if (/^WEBVTT/im.test(raw) || /-->/.test(raw)) raw = vttToText(raw);

  const kindIn = String(formData.get("kind") ?? "morning");
  const kind = kindIn === "evening" ? "evening" : kindIn === "other" ? "other" : "morning";

  return processTranscriptCore({
    me,
    rawText: raw,
    kind,
    meetingDate: String(formData.get("meetingDate") || todayKey()),
    subject: String(formData.get("subject") || "Standup"),
    source: file instanceof File && file.size > 0 ? "upload" : "paste",
  });
}

// ---------------- Core pipeline ----------------

async function processTranscriptCore(opts: {
  me: User;
  rawText: string;
  kind: "morning" | "evening" | "other";
  meetingDate: string;
  subject: string;
  source: "teams" | "paste" | "upload";
}) {
  const { me } = opts;
  const members = (await getVisibleUsers(me)).filter((u) => u.active);
  const month = monthKey(new Date(opts.meetingDate + "T00:00:00"));

  const memberTasks = await db.query.tasks.findMany({
    where: and(
      inArray(schema.tasks.userId, members.map((m) => m.id)),
      eq(schema.tasks.month, month)
    ),
    with: { user: true },
  });

  const [transcript] = await db
    .insert(schema.transcripts)
    .values({
      uploaderId: me.id,
      meetingSubject: opts.subject,
      meetingDate: opts.meetingDate,
      kind: opts.kind,
      source: opts.source,
      rawText: opts.rawText,
    })
    .returning();

  let extraction;
  try {
    extraction = await extractFromTranscript({
      raw: opts.rawText,
      kind: opts.kind,
      memberNames: members.map((m) => m.name),
      existingTasks: memberTasks.map((t) => ({ member: t.user.name, title: t.title })),
    });
  } catch (e) {
    await db.delete(schema.transcripts).where(eq(schema.transcripts.id, transcript.id));
    return {
      error:
        "AI extraction failed — check AWS Bedrock credentials / model access. Details: " +
        (e instanceof Error ? e.message.slice(0, 300) : String(e)),
    };
  }

  const proposals: (typeof schema.aiProposals.$inferInsert)[] = [];

  for (const entry of extraction.entries) {
    const userId = matchUser(entry.memberName, members);
    if (!entry.yesterday && !entry.today && !entry.blockers) continue;
    proposals.push({
      transcriptId: transcript.id,
      userId,
      kind: "standup",
      payload: {
        memberName: entry.memberName,
        yesterday: entry.yesterday,
        today: entry.today,
        blockers: entry.blockers,
      } satisfies ProposalPayload,
    });
  }

  for (const tu of extraction.taskUpdates) {
    const userId = matchUser(tu.memberName, members);
    const candidates = memberTasks.filter((t) => !userId || t.userId === userId);
    const title = tu.taskTitle.toLowerCase();
    const matched =
      candidates.find((t) => t.title.toLowerCase() === title) ??
      candidates.find(
        (t) => t.title.toLowerCase().includes(title) || title.includes(t.title.toLowerCase())
      );
    proposals.push({
      transcriptId: transcript.id,
      userId,
      kind: "task_update",
      payload: {
        memberName: tu.memberName,
        taskTitle: tu.taskTitle,
        matchedTaskId: matched?.id,
        newStatus: tu.newStatus,
        percentComplete: tu.percentComplete,
        update: tu.update,
        blockers: tu.blockers,
      } satisfies ProposalPayload,
    });
  }

  for (const nt of extraction.newTasks) {
    const userId = matchUser(nt.memberName, members);
    proposals.push({
      transcriptId: transcript.id,
      userId,
      kind: "new_task",
      payload: {
        memberName: nt.memberName,
        taskTitle: nt.taskTitle,
        note: nt.note,
      } satisfies ProposalPayload,
    });
  }

  if (proposals.length) await db.insert(schema.aiProposals).values(proposals);

  await db
    .update(schema.transcripts)
    .set({ summary: extraction.summary, processedAt: new Date() })
    .where(eq(schema.transcripts.id, transcript.id));

  await logAudit({
    actor: me,
    action: "transcript.process",
    entity: "transcript",
    entityId: transcript.id,
    detail: { subject: opts.subject, source: opts.source, proposals: proposals.length },
  });

  revalidateAll();
  return { ok: true as const, transcriptId: transcript.id, proposalCount: proposals.length };
}

// ---------------- Proposal review ----------------

async function loadProposal(id: string) {
  const proposal = await db.query.aiProposals.findFirst({
    where: eq(schema.aiProposals.id, id),
    with: { transcript: true },
  });
  if (!proposal) throw new Error("Proposal not found");
  return proposal;
}

export async function approveProposal(formData: FormData) {
  const me = await getCurrentUser();
  const proposal = await loadProposal(String(formData.get("proposalId")));
  if (proposal.status !== "pending") return;
  if (!proposal.userId) throw new Error("Assign this proposal to a member first");
  const allowed =
    proposal.userId === me.id || (await canManage(me, proposal.userId)) || me.isAdmin;
  if (!allowed) throw new Error("Not allowed");

  const p = proposal.payload;
  const t = proposal.transcript;
  const standupKind = t.kind === "evening" ? "evening" : "morning";
  const month = monthKey(new Date(t.meetingDate + "T00:00:00"));

  if (proposal.kind === "standup") {
    await db
      .insert(schema.standups)
      .values({
        userId: proposal.userId,
        date: t.meetingDate,
        kind: standupKind,
        yesterday: p.yesterday || null,
        today: p.today || null,
        blockers: p.blockers || null,
        source: "ai",
        transcriptId: t.id,
        updatedAt: new Date(),
      })
      .onConflictDoUpdate({
        target: [schema.standups.userId, schema.standups.date, schema.standups.kind],
        set: {
          yesterday: p.yesterday || null,
          today: p.today || null,
          blockers: p.blockers || null,
          source: "ai",
          transcriptId: t.id,
          updatedAt: new Date(),
        },
      });
  } else if (proposal.kind === "task_update" && p.matchedTaskId) {
    const task = await db.query.tasks.findFirst({ where: eq(schema.tasks.id, p.matchedTaskId) });
    if (task) {
      const stamp = t.meetingDate.slice(5); // MM-DD
      const appended = p.update
        ? [task.weeklyUpdate, `[${stamp}] ${p.update}`].filter(Boolean).join("\n")
        : task.weeklyUpdate;
      await db
        .update(schema.tasks)
        .set({
          status: p.newStatus ?? task.status,
          percentComplete:
            p.newStatus === "Done" ? 100 : (p.percentComplete ?? task.percentComplete),
          weeklyUpdate: appended,
          blockers: p.blockers || task.blockers,
          updatedAt: new Date(),
        })
        .where(eq(schema.tasks.id, task.id));
    }
  } else {
    // new_task, or task_update that didn't match an existing task
    await db.insert(schema.tasks).values({
      userId: proposal.userId,
      month,
      title: p.taskTitle ?? "New task from standup",
      status: p.newStatus ?? "In Progress",
      percentComplete: p.percentComplete ?? 0,
      weeklyUpdate: p.update ?? p.note ?? null,
      blockers: p.blockers || null,
      startDate: t.meetingDate,
    });
  }

  await db
    .update(schema.aiProposals)
    .set({ status: "approved", reviewedById: me.id, reviewedAt: new Date() })
    .where(eq(schema.aiProposals.id, proposal.id));

  await logAudit({
    actor: me,
    viaAi: true,
    action: `proposal.approve.${proposal.kind}`,
    entity: "ai_proposal",
    entityId: proposal.id,
    detail: p,
  });
  revalidateAll();
}

export async function rejectProposal(formData: FormData) {
  const me = await getCurrentUser();
  const proposal = await loadProposal(String(formData.get("proposalId")));
  if (proposal.status !== "pending") return;
  await db
    .update(schema.aiProposals)
    .set({ status: "rejected", reviewedById: me.id, reviewedAt: new Date() })
    .where(eq(schema.aiProposals.id, proposal.id));
  await logAudit({
    actor: me,
    action: "proposal.reject",
    entity: "ai_proposal",
    entityId: proposal.id,
  });
  revalidateAll();
}

export async function reassignProposal(formData: FormData) {
  const me = await getCurrentUser();
  const proposal = await loadProposal(String(formData.get("proposalId")));
  const userId = String(formData.get("userId"));
  if (!userId) return;
  if (!(await canManage(me, userId)) && userId !== me.id) throw new Error("Not allowed");
  await db
    .update(schema.aiProposals)
    .set({ userId })
    .where(eq(schema.aiProposals.id, proposal.id));
  revalidateAll();
}

export async function approveAllForTranscript(formData: FormData) {
  const me = await getCurrentUser();
  const transcriptId = String(formData.get("transcriptId"));
  const pending = await db.query.aiProposals.findMany({
    where: and(
      eq(schema.aiProposals.transcriptId, transcriptId),
      eq(schema.aiProposals.status, "pending")
    ),
  });
  for (const prop of pending) {
    if (!prop.userId) continue; // unassigned — needs manual attention
    const fd = new FormData();
    fd.set("proposalId", prop.id);
    try {
      await approveProposal(fd);
    } catch {
      // keep going; individual failures stay pending
    }
  }
  revalidateAll();
}

// ---------------- Weekly digest ----------------

export async function generateTeamDigest(): Promise<{ text?: string; error?: string }> {
  const me = await getCurrentUser();
  if (!(await isManager(me))) return { error: "Manager access required" };
  const ids = await getVisibleUserIds(me);
  const since = shiftDate(todayKey(), -7);

  const [members, recentStandups, reviews] = await Promise.all([
    getVisibleUsers(me),
    db.query.standups.findMany({
      where: and(inArray(schema.standups.userId, ids), gte(schema.standups.date, since)),
      with: { user: true },
      orderBy: [desc(schema.standups.date)],
    }),
    db.query.monthlyReviews.findMany({
      where: and(inArray(schema.monthlyReviews.userId, ids), eq(schema.monthlyReviews.month, monthKey())),
      with: { user: true },
    }),
  ]);

  const context = [
    `Team (${members.length}): ${members.map((m) => `${m.name} (${m.roleTitle})`).join(", ")}`,
    "",
    "This month's tracker:",
    ...reviews.map(
      (r) =>
        `- ${r.user.name}: ${r.status}, ${r.tasksCompleted}/${r.tasksPlanned} tasks, score ${r.perfScore ?? "n/a"}. ${r.remarks ?? ""}`
    ),
    "",
    "Standups (last 7 days):",
    ...recentStandups
      .slice(0, 60)
      .map(
        (s) =>
          `- ${s.date} ${s.kind} ${s.user.name}: did: ${s.yesterday ?? "-"} | next: ${s.today ?? "-"} | blockers: ${s.blockers ?? "none"}`
      ),
  ].join("\n");

  try {
    const text = await generateDigest(context);
    await logAudit({ actor: me, action: "digest.generate", entity: "digest" });
    return { text };
  } catch (e) {
    return {
      error:
        "Digest generation failed — check Bedrock credentials. " +
        (e instanceof Error ? e.message.slice(0, 200) : ""),
    };
  }
}
