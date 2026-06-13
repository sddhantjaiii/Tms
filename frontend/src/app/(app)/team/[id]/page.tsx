import { notFound } from "next/navigation";
import { Award, MessageSquareHeart, Moon, Sun } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { changeOwnPassword, upsertMonthlyReview } from "@/app/actions";
import { completionRate, fmtPct, monthKey, monthLabel, dateLabel, shiftDate, todayKey } from "@/lib/utils";
import { Avatar, Card, PageHeader, ScorePill, StatusBadge, EmptyState } from "@/components/ui";
import { MONTHLY_STATUSES } from "@/lib/types";
import { TaskList, AddTaskForm } from "@/components/task-table";
import { MonthNav } from "@/components/month-nav";
import type { ApiUser, ApiTask, ApiReview, ApiStandup, ApiNote, ApiAward, ApiFeedback } from "@/lib/types";
import { NotesPanel } from "@/components/notes-panel";
import { ReviewDraftButton } from "@/components/review-draft-button";
import { ValueIcon } from "@/components/value-icon";

export default async function MemberPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ month?: string }>;
}) {
  const { id } = await params;
  const sp = await searchParams;
  const me = await getMe();
  const month = /^\d{4}-\d{2}-01$/.test(sp.month ?? "") ? sp.month! : monthKey();

  let member: ApiUser & { canManage: boolean };
  try {
    member = await api<ApiUser & { canManage: boolean }>(`/api/users/${id}`);
  } catch {
    notFound();
  }

  const manages = member.canManage;
  const isSelf = me.user.id === id;
  const selfOrManager = isSelf || manages;

  const thirtyDaysAgo = shiftDate(todayKey(), -30);
  const today = todayKey();

  const [tasks, allReviews, standupEntries, notes, awards, feedback] = await Promise.all([
    api<ApiTask[]>(`/api/tasks?month=${month}&userId=${id}`),
    api<ApiReview[]>(`/api/reviews?userId=${id}`),
    api<ApiStandup[]>(`/api/standups?from=${thirtyDaysAgo}&to=${today}`),
    api<ApiNote[]>(`/api/notes?subjectId=${id}`),
    api<ApiAward[]>(`/api/awards?toUserId=${id}`),
    selfOrManager
      ? api<ApiFeedback[]>(`/api/feedback?toUserId=${id}&box=received`)
      : Promise.resolve([] as ApiFeedback[]),
  ]);

  // Group issued public awards by value for the badge strip tally.
  const badgeAwards = awards.filter((a) => a.status === "issued" && a.visibility === "public");
  const badgesByValue = badgeAwards.reduce<Record<string, { value: ApiAward; count: number }>>((acc, a) => {
    const cur = acc[a.valueKey];
    if (cur) cur.count += 1;
    else acc[a.valueKey] = { value: a, count: 1 };
    return acc;
  }, {});
  const badgeStrip = Object.values(badgesByValue).sort((x, y) => y.count - x.count);
  const recentFeedback = [...feedback]
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
    .slice(0, 6);

  const review = allReviews.find((r) => r.month === month) ?? null;
  const pastReviews = [...allReviews].sort((a, b) => b.month.localeCompare(a.month)).slice(0, 12);
  const standupHistory = standupEntries
    .filter((s) => s.userId === id)
    .sort((a, b) => b.date.localeCompare(a.date) || b.kind.localeCompare(a.kind))
    .slice(0, 10);

  return (
    <>
      <PageHeader
        title={member.name}
        subtitle={`${member.roleTitle}${member.projectName ? ` · ${member.projectName}` : ""}${member.managerName ? ` · reports to ${member.managerName}` : " · top of reporting chain"}`}
        actions={<MonthNav month={month} basePath={`/team/${id}`} />}
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="card-pad flex items-center gap-4">
          <Avatar name={member.name} size="lg" />
          <div className="min-w-0">
            <div className="font-medium">{member.name}</div>
            <div className="text-xs text-neutral-500">{member.email}</div>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {member.isAdmin ? <span className="badge bg-ink text-white">Admin</span> : null}
              {!member.active ? <span className="badge bg-neutral-100 text-neutral-500">Inactive</span> : null}
              <span className="badge bg-neutral-100 text-neutral-600">{member.allocationPct}% allocated</span>
            </div>
          </div>
        </Card>

        <Card className="card-pad lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="section-title">{monthLabel(month)} review</h3>
            {review ? (
              <div className="flex items-center gap-2">
                <StatusBadge status={review.status} />
                <ScorePill score={review.perfScore} />
              </div>
            ) : null}
          </div>

          {manages ? (
            <form action={upsertMonthlyReview} className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <input type="hidden" name="userId" value={id} />
              <input type="hidden" name="month" value={month} />
              <div className="col-span-2">
                <label className="label">Assigned project</label>
                <input name="project" defaultValue={review?.project ?? member.projectName ?? ""} className="input" />
              </div>
              <div className="col-span-2">
                <label className="label">Core tasks / responsibilities</label>
                <input name="coreTasks" defaultValue={review?.coreTasks ?? ""} className="input" />
              </div>
              <div>
                <label className="label">Status</label>
                <select name="status" defaultValue={review?.status ?? "On Track"} className="input">
                  {MONTHLY_STATUSES.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label">Planned</label>
                <input name="tasksPlanned" type="number" min={0} defaultValue={review?.tasksPlanned ?? 0} className="input" />
              </div>
              <div>
                <label className="label">Completed</label>
                <input name="tasksCompleted" type="number" min={0} defaultValue={review?.tasksCompleted ?? 0} className="input" />
              </div>
              <div>
                <label className="label">Score (1–5)</label>
                <input name="perfScore" type="number" step="0.1" min={1} max={5} defaultValue={review?.perfScore ?? ""} className="input" />
              </div>
              <div className="col-span-2 sm:col-span-3">
                <label className="label">Remarks / blockers</label>
                <input name="remarks" defaultValue={review?.remarks ?? ""} className="input" />
              </div>
              <div className="flex items-end">
                <button className="btn-primary w-full">Save review</button>
              </div>
              <ReviewDraftButton userId={id} month={month} />
            </form>
          ) : review ? (
            <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
              <div>
                <div className="label">Project</div>
                {review.project ?? "—"}
              </div>
              <div>
                <div className="label">Tasks</div>
                {review.tasksCompleted}/{review.tasksPlanned} ({fmtPct(completionRate(review.tasksPlanned, review.tasksCompleted))})
              </div>
              <div>
                <div className="label">Core tasks</div>
                {review.coreTasks ?? "—"}
              </div>
              <div>
                <div className="label">Remarks</div>
                {review.remarks ?? "—"}
              </div>
            </div>
          ) : (
            <EmptyState title="No review for this month yet" />
          )}
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card className="card-pad">
          <div className="mb-3 flex items-center gap-2">
            <Award className="h-3.5 w-3.5 text-amber-500" />
            <h3 className="section-title">Recognition</h3>
            <span className="text-[11px] text-neutral-400">— public badges {member.name} has earned</span>
          </div>
          {badgeStrip.length === 0 ? (
            <p className="text-xs text-neutral-400">No badges yet.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {badgeStrip.map((b) => (
                <span key={b.value.valueKey} className={`bdg ${b.value.valueColorClass} inline-flex items-center gap-1.5`}>
                  <ValueIcon icon={b.value.valueIcon} />
                  {b.value.valueLabel}
                  <span className="ml-0.5 rounded-full bg-black/10 px-1.5 text-[11px] font-semibold tabular-nums">{b.count}</span>
                </span>
              ))}
            </div>
          )}
        </Card>

        {selfOrManager ? (
          <Card className="card-pad">
            <div className="mb-3 flex items-center gap-2">
              <MessageSquareHeart className="h-3.5 w-3.5 text-rose-500" />
              <h3 className="section-title">Recent feedback</h3>
              <span className="text-[11px] text-neutral-400">— {isSelf ? "feedback you've received" : `received by ${member.name}`}</span>
            </div>
            {recentFeedback.length === 0 ? (
              <p className="text-xs text-neutral-400">No feedback yet.</p>
            ) : (
              <ul className="space-y-2.5">
                {recentFeedback.map((f) => (
                  <li key={f.id} className="rounded-xl border border-line/70 p-3">
                    <div className="mb-1.5 flex flex-wrap items-center gap-2 text-[11px] text-neutral-400">
                      <span className="badge bg-neutral-100 text-neutral-600">{f.type.replace("_", " ")}</span>
                      {dateLabel(f.createdAt.slice(0, 10))} · {f.fromUserName}
                    </div>
                    {f.ratings && Object.keys(f.ratings).length > 0 ? (
                      <div className="mb-1.5 flex flex-wrap gap-1.5">
                        {Object.entries(f.ratings).map(([key, score]) => (
                          <span key={key} className="inline-flex items-center gap-1 rounded bg-neutral-50 px-1.5 py-0.5 text-[11px] text-neutral-600">
                            <span className="capitalize">{key.replace("_", " ")}</span>
                            <span className="font-semibold tabular-nums text-amber-600">{score}/5</span>
                          </span>
                        ))}
                      </div>
                    ) : null}
                    {f.body ? <p className="text-sm text-neutral-700">{f.body}</p> : null}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        ) : null}
      </div>

      {manages && me.user.id !== id ? (
        <Card className="card-pad mt-4">
          <NotesPanel subjectId={id} subjectName={member.name} notes={notes} />
        </Card>
      ) : null}

      <Card className="card-pad mt-4">
        <h3 className="section-title mb-3">Tasks · {monthLabel(month)}</h3>
        <TaskList tasks={tasks} viewerId={me.user.id} managesOwner={() => manages} />
        {(me.user.id === id || manages) && <AddTaskForm userId={id} month={month} />}
      </Card>

      {me.user.id === id ? (
        <Card className="card-pad mt-4">
          <h3 className="section-title mb-3">Change my password</h3>
          <form action={changeOwnPassword} className="flex flex-wrap items-end gap-3">
            <div>
              <label className="label">Current password</label>
              <input name="currentPassword" type="password" required autoComplete="current-password" className="input w-52" />
            </div>
            <div>
              <label className="label">New password (min 8)</label>
              <input name="newPassword" type="password" required minLength={8} autoComplete="new-password" className="input w-52" />
            </div>
            <button className="btn-primary">Update password</button>
          </form>
        </Card>
      ) : null}

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card className="card-pad">
          <h3 className="section-title mb-3">Recent standups</h3>
          {standupHistory.length === 0 ? (
            <EmptyState title="No standups recorded" />
          ) : (
            <ul className="space-y-2.5">
              {standupHistory.map((s) => (
                <li key={s.id} className="rounded-xl border border-line/70 p-3">
                  <div className="mb-1.5 flex items-center gap-2 text-xs font-medium text-neutral-500">
                    {s.kind === "morning" ? (
                      <Sun className="h-3.5 w-3.5 text-amber-500" />
                    ) : (
                      <Moon className="h-3.5 w-3.5 text-indigo-500" />
                    )}
                    {dateLabel(s.date)} · {s.kind}
                    {s.source === "ai" ? (
                      <span className="rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-medium text-brand-600">from transcript</span>
                    ) : null}
                  </div>
                  <dl className="space-y-1 text-xs text-neutral-600">
                    {s.yesterday ? (
                      <div>
                        <dt className="inline font-medium text-neutral-400">Done: </dt>
                        <dd className="inline">{s.yesterday}</dd>
                      </div>
                    ) : null}
                    {s.today ? (
                      <div>
                        <dt className="inline font-medium text-neutral-400">Next: </dt>
                        <dd className="inline">{s.today}</dd>
                      </div>
                    ) : null}
                    {s.blockers ? (
                      <div>
                        <dt className="inline font-medium text-rose-500">Blockers: </dt>
                        <dd className="inline">{s.blockers}</dd>
                      </div>
                    ) : null}
                  </dl>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="card-pad">
          <h3 className="section-title mb-3">Performance history</h3>
          {pastReviews.length === 0 ? (
            <EmptyState title="No history yet" />
          ) : (
            <table className="table-base">
              <thead>
                <tr>
                  <th>Month</th>
                  <th>Status</th>
                  <th>Tasks</th>
                  <th>Score</th>
                </tr>
              </thead>
              <tbody>
                {pastReviews.map((r) => (
                  <tr key={r.id}>
                    <td className="font-medium">{monthLabel(r.month)}</td>
                    <td>
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="tabular-nums">
                      {r.tasksCompleted}/{r.tasksPlanned}
                    </td>
                    <td>
                      <ScorePill score={r.perfScore} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>
    </>
  );
}
