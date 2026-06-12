import { notFound } from "next/navigation";
import { and, desc, eq } from "drizzle-orm";
import { Moon, Sun } from "lucide-react";
import { db, schema } from "@/db";
import { canManage, canView, getCurrentUser } from "@/lib/rbac";
import { changeOwnPassword, upsertMonthlyReview } from "@/app/actions";
import { completionRate, fmtPct, monthKey, monthLabel, dateLabel } from "@/lib/utils";
import { Avatar, Card, PageHeader, ScorePill, StatusBadge, EmptyState } from "@/components/ui";
import { MONTHLY_STATUSES } from "@/db/schema";
import { TaskList, AddTaskForm } from "@/components/task-table";
import { MonthNav } from "@/components/month-nav";

export default async function MemberPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ month?: string }>;
}) {
  const { id } = await params;
  const sp = await searchParams;
  const me = await getCurrentUser();
  if (!(await canView(me, id))) notFound();

  const member = await db.query.users.findFirst({
    where: eq(schema.users.id, id),
    with: { manager: true, project: true },
  });
  if (!member) notFound();

  const month = /^\d{4}-\d{2}-01$/.test(sp.month ?? "") ? sp.month! : monthKey();
  const manages = await canManage(me, id);

  const [review, tasks, standupHistory, pastReviews] = await Promise.all([
    db.query.monthlyReviews.findFirst({
      where: and(eq(schema.monthlyReviews.userId, id), eq(schema.monthlyReviews.month, month)),
    }),
    db.query.tasks.findMany({
      where: and(eq(schema.tasks.userId, id), eq(schema.tasks.month, month)),
      orderBy: [desc(schema.tasks.updatedAt)],
    }),
    db.query.standups.findMany({
      where: eq(schema.standups.userId, id),
      orderBy: [desc(schema.standups.date), desc(schema.standups.kind)],
      limit: 10,
    }),
    db.query.monthlyReviews.findMany({
      where: eq(schema.monthlyReviews.userId, id),
      orderBy: [desc(schema.monthlyReviews.month)],
      limit: 12,
    }),
  ]);

  return (
    <>
      <PageHeader
        title={member.name}
        subtitle={`${member.roleTitle}${member.project ? ` · ${member.project.name}` : ""}${member.manager ? ` · reports to ${member.manager.name}` : " · top of reporting chain"}`}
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
                <input name="project" defaultValue={review?.project ?? member.project?.name ?? ""} className="input" />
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

      <Card className="card-pad mt-4">
        <h3 className="section-title mb-3">Tasks · {monthLabel(month)}</h3>
        <TaskList tasks={tasks} viewerId={me.id} managesOwner={() => manages} />
        {(me.id === id || manages) && <AddTaskForm userId={id} month={month} />}
      </Card>

      {me.id === id ? (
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
