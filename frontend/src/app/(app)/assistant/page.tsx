import { redirect } from "next/navigation";
import { CheckCheck, ClipboardList, FolderPlus, MessageSquareText, PlusCircle, Sun } from "lucide-react";
import { getMe, api } from "@/lib/api";
import {
  approveAllForTranscript,
  approveProposal,
  rejectProposal,
  reassignProposal,
} from "@/app/ai-actions";
import { dateLabel } from "@/lib/utils";
import { Avatar, Card, EmptyState, PageHeader, StatusBadge } from "@/components/ui";
import { TranscriptImport } from "@/components/transcript-import";
import type { ApiUser, ApiTranscript, ApiProposal } from "@/lib/types";

export const metadata = { title: "AI Assistant" };

const KIND_META: Record<string, { label: string; icon: React.ReactNode }> = {
  standup: { label: "Standup entry", icon: <Sun className="h-3.5 w-3.5" /> },
  task_update: { label: "Task update", icon: <ClipboardList className="h-3.5 w-3.5" /> },
  new_task: { label: "New task", icon: <PlusCircle className="h-3.5 w-3.5" /> },
  new_project: { label: "New project", icon: <FolderPlus className="h-3.5 w-3.5" /> },
};

export default async function AssistantPage() {
  const me = await getMe();
  if (!me.isManager) redirect("/");

  const [members, recentTranscripts, pending] = await Promise.all([
    api<ApiUser[]>("/api/users").then((u) => u.filter((m) => m.active)),
    api<ApiTranscript[]>("/api/assistant/transcripts?limit=10"),
    api<ApiProposal[]>("/api/assistant/proposals?status=pending"),
  ]);

  // group pending proposals by transcript
  const groups = new Map<
    string,
    { transcriptId: string; meetingDate: string; meetingKind: string; subject: string; items: ApiProposal[] }
  >();
  for (const p of pending) {
    const g = groups.get(p.transcriptId) ?? {
      transcriptId: p.transcriptId,
      meetingDate: p.meetingDate,
      meetingKind: p.meetingKind,
      subject: p.subject,
      items: [] as ApiProposal[],
    };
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
                {[...groups.values()].map(({ transcriptId, meetingDate, meetingKind, subject, items }) => (
                  <div key={transcriptId} className="rounded-xl border border-line">
                    <div className="flex flex-wrap items-center gap-2 border-b border-line bg-neutral-50/70 px-4 py-2.5">
                      <MessageSquareText className="h-4 w-4 text-brand-600" />
                      <span className="text-sm font-medium">{subject ?? "Standup"}</span>
                      <span className="text-xs text-neutral-400">
                        {dateLabel(meetingDate)} · {meetingKind} · pending
                      </span>
                      <form action={approveAllForTranscript} className="ml-auto">
                        <input type="hidden" name="transcriptId" value={transcriptId} />
                        <button className="btn-success px-3 py-1.5 text-xs">
                          <CheckCheck className="h-3.5 w-3.5" /> Approve all assigned
                        </button>
                      </form>
                    </div>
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
                                {p.userId && p.userName ? (
                                  <span className="flex items-center gap-1.5 font-medium">
                                    <Avatar name={p.userName} size="sm" className="!h-5 !w-5 !text-[9px]" />
                                    {p.userName}
                                  </span>
                                ) : (
                                  <form action={reassignProposal} className="flex items-center gap-2">
                                    <input type="hidden" name="proposalId" value={p.id} />
                                    <span className="badge bg-amber-50 text-amber-700">
                                      Unmatched: &quot;{pay.memberName ?? "?"}&quot;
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
                                  {p.kind === "new_project" ? (
                                    <>
                                      <p className="font-medium text-ink">{pay.name}</p>
                                      {pay.description ? <p>{pay.description}</p> : null}
                                      {pay.sourceMeetingSubject ? (
                                        <p className="text-neutral-400">
                                          from &quot;{pay.sourceMeetingSubject}&quot;
                                        </p>
                                      ) : null}
                                    </>
                                  ) : p.kind === "standup" ? (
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
                  </tr>
                </thead>
                <tbody>
                  {recentTranscripts.map((t) => (
                    <tr key={t.id}>
                      <td className="font-medium">{t.subject ?? "Standup"}</td>
                      <td className="text-neutral-500">{dateLabel(t.date)}</td>
                      <td>
                        <span className="badge bg-neutral-100 text-neutral-600">{t.source}</span>
                      </td>
                      <td className="text-xs text-neutral-500">{t.proposalCount} total</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
