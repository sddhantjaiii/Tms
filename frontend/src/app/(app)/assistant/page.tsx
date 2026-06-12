import { redirect } from "next/navigation";
import { and, desc, eq, inArray, isNull, or } from "drizzle-orm";
import { CheckCheck, ClipboardList, MessageSquareText, PlusCircle, Sun } from "lucide-react";
import { db, schema } from "@/db";
import { getCurrentUser, getVisibleUsers, getVisibleUserIds, isManager } from "@/lib/rbac";
import {
  approveAllForTranscript,
  approveProposal,
  rejectProposal,
  reassignProposal,
} from "@/app/ai-actions";
import { dateLabel } from "@/lib/utils";
import { Avatar, Card, EmptyState, PageHeader, StatusBadge } from "@/components/ui";
import { TranscriptImport } from "@/components/transcript-import";

export const metadata = { title: "AI Assistant" };

const KIND_META: Record<string, { label: string; icon: React.ReactNode }> = {
  standup: { label: "Standup entry", icon: <Sun className="h-3.5 w-3.5" /> },
  task_update: { label: "Task update", icon: <ClipboardList className="h-3.5 w-3.5" /> },
  new_task: { label: "New task", icon: <PlusCircle className="h-3.5 w-3.5" /> },
};

export default async function AssistantPage() {
  const me = await getCurrentUser();
  if (!(await isManager(me))) redirect("/");

  const members = (await getVisibleUsers(me)).filter((u) => u.active);
  const visibleIds = await getVisibleUserIds(me);

  const proposalScope = me.isAdmin
    ? eq(schema.aiProposals.status, "pending")
    : and(
        eq(schema.aiProposals.status, "pending"),
        or(
          inArray(schema.aiProposals.userId, visibleIds),
          isNull(schema.aiProposals.userId)
        )
      );

  const [pending, recentTranscripts] = await Promise.all([
    db.query.aiProposals.findMany({
      where: proposalScope,
      with: { transcript: true, user: true },
      orderBy: [desc(schema.aiProposals.createdAt)],
    }),
    db.query.transcripts.findMany({
      orderBy: [desc(schema.transcripts.createdAt)],
      limit: 8,
      with: { proposals: true, uploader: true },
    }),
  ]);

  // group pending proposals by transcript
  const groups = new Map<string, { transcript: (typeof pending)[number]["transcript"]; items: typeof pending }>();
  for (const p of pending) {
    const g = groups.get(p.transcriptId) ?? { transcript: p.transcript, items: [] as typeof pending };
    g.items.push(p);
    groups.set(p.transcriptId, g);
  }

  return (
    <>
      <PageHeader
        title="AI Assistant"
        subtitle="Import standup transcripts — AI drafts the updates, you stay in control. Nothing changes without approval."
      />

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="card-pad lg:col-span-2">
          <h3 className="section-title mb-3">Import a transcript</h3>
          <TranscriptImport />
        </Card>

        <div className="space-y-4 lg:col-span-3">
          <Card className="card-pad">
            <h3 className="section-title mb-3">
              Pending approvals {pending.length ? `(${pending.length})` : ""}
            </h3>
            {groups.size === 0 ? (
              <EmptyState
                title="Nothing waiting for review"
                hint="Import a transcript and proposed updates will appear here"
              />
            ) : (
              <div className="space-y-5">
                {[...groups.values()].map(({ transcript, items }) => (
                  <div key={transcript.id} className="rounded-xl border border-line">
                    <div className="flex flex-wrap items-center gap-2 border-b border-line bg-neutral-50/70 px-4 py-2.5">
                      <MessageSquareText className="h-4 w-4 text-brand-600" />
                      <span className="text-sm font-medium">{transcript.meetingSubject ?? "Standup"}</span>
                      <span className="text-xs text-neutral-400">
                        {dateLabel(transcript.meetingDate)} · {transcript.kind} · via {transcript.source}
                      </span>
                      <form action={approveAllForTranscript} className="ml-auto">
                        <input type="hidden" name="transcriptId" value={transcript.id} />
                        <button className="btn-success px-3 py-1.5 text-xs">
                          <CheckCheck className="h-3.5 w-3.5" /> Approve all assigned
                        </button>
                      </form>
                    </div>
                    {transcript.summary ? (
                      <p className="border-b border-line/60 px-4 py-2 text-xs italic text-neutral-500">
                        {transcript.summary}
                      </p>
                    ) : null}
                    <ul className="divide-y divide-line/60">
                      {items.map((p) => {
                        const meta = KIND_META[p.kind] ?? KIND_META.standup;
                        const pay = p.payload;
                        return (
                          <li key={p.id} className="px-4 py-3">
                            <div className="flex flex-wrap items-start gap-3">
                              <span className="badge mt-0.5 border border-line bg-white text-neutral-500">
                                {meta.icon} {meta.label}
                              </span>
                              <div className="min-w-0 flex-1 text-sm">
                                {p.user ? (
                                  <span className="flex items-center gap-1.5 font-medium">
                                    <Avatar name={p.user.name} size="sm" className="!h-5 !w-5 !text-[9px]" />
                                    {p.user.name}
                                  </span>
                                ) : (
                                  <form action={reassignProposal} className="flex items-center gap-2">
                                    <input type="hidden" name="proposalId" value={p.id} />
                                    <span className="badge bg-amber-50 text-amber-700">
                                      Unmatched: “{pay.memberName ?? "?"}”
                                    </span>
                                    <select name="userId" className="input w-36 py-1 text-xs" defaultValue="">
                                      <option value="" disabled>
                                        Assign to…
                                      </option>
                                      {members.map((m) => (
                                        <option key={m.id} value={m.id}>
                                          {m.name}
                                        </option>
                                      ))}
                                    </select>
                                    <button className="btn-ghost px-2 py-1 text-xs">Assign</button>
                                  </form>
                                )}

                                <div className="mt-1.5 space-y-1 text-xs text-neutral-600">
                                  {p.kind === "standup" ? (
                                    <>
                                      {pay.yesterday ? (
                                        <p>
                                          <span className="font-medium text-neutral-400">Done: </span>
                                          {pay.yesterday}
                                        </p>
                                      ) : null}
                                      {pay.today ? (
                                        <p>
                                          <span className="font-medium text-neutral-400">Next: </span>
                                          {pay.today}
                                        </p>
                                      ) : null}
                                      {pay.blockers ? (
                                        <p>
                                          <span className="font-medium text-rose-500">Blockers: </span>
                                          {pay.blockers}
                                        </p>
                                      ) : null}
                                    </>
                                  ) : (
                                    <>
                                      <p className="font-medium text-ink">
                                        {pay.taskTitle}
                                        {p.kind === "task_update" && !pay.matchedTaskId ? (
                                          <span className="ml-2 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-700">
                                            no matching task — will create
                                          </span>
                                        ) : null}
                                      </p>
                                      <p className="flex flex-wrap items-center gap-2">
                                        {pay.newStatus ? <StatusBadge status={pay.newStatus} /> : null}
                                        {pay.percentComplete != null ? (
                                          <span className="tabular-nums">{pay.percentComplete}%</span>
                                        ) : null}
                                        {pay.update ?? pay.note ?? ""}
                                      </p>
                                      {pay.blockers ? (
                                        <p>
                                          <span className="font-medium text-rose-500">Blockers: </span>
                                          {pay.blockers}
                                        </p>
                                      ) : null}
                                    </>
                                  )}
                                </div>
                              </div>

                              <div className="flex shrink-0 gap-1.5">
                                <form action={approveProposal}>
                                  <input type="hidden" name="proposalId" value={p.id} />
                                  <button className="btn-success px-3 py-1.5 text-xs" disabled={!p.userId}>
                                    Approve
                                  </button>
                                </form>
                                <form action={rejectProposal}>
                                  <input type="hidden" name="proposalId" value={p.id} />
                                  <button className="btn-danger px-3 py-1.5 text-xs">Reject</button>
                                </form>
                              </div>
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="card-pad">
            <h3 className="section-title mb-3">Recent transcripts</h3>
            {recentTranscripts.length === 0 ? (
              <EmptyState title="No transcripts yet" />
            ) : (
              <table className="table-base">
                <thead>
                  <tr>
                    <th>Meeting</th>
                    <th>Date</th>
                    <th>Source</th>
                    <th>Proposals</th>
                    <th>Imported by</th>
                  </tr>
                </thead>
                <tbody>
                  {recentTranscripts.map((t) => {
                    const approved = t.proposals.filter((p) => p.status === "approved").length;
                    const pend = t.proposals.filter((p) => p.status === "pending").length;
                    return (
                      <tr key={t.id}>
                        <td className="font-medium">{t.meetingSubject ?? "Standup"}</td>
                        <td className="text-neutral-500">{dateLabel(t.meetingDate)}</td>
                        <td>
                          <span className="badge bg-neutral-100 text-neutral-600">{t.source}</span>
                        </td>
                        <td className="text-xs text-neutral-500">
                          {approved} approved{pend ? `, ${pend} pending` : ""}
                        </td>
                        <td className="text-xs text-neutral-500">{t.uploader?.name ?? "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
