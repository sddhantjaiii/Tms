import Link from "next/link";
import { and, desc, eq, gte, inArray } from "drizzle-orm";
import { AlertTriangle, ArrowRight, CheckCircle2, Moon, Sun } from "lucide-react";
import { db, schema } from "@/db";
import { getCurrentUser, getVisibleUsers, isManager } from "@/lib/rbac";
import { completionRate, fmtPct, monthKey, monthLabel, shiftMonth, todayKey, dateLabel } from "@/lib/utils";
import { Avatar, Card, PageHeader, Stat, StatusBadge, EmptyState } from "@/components/ui";
import { PlannedVsCompletedChart, StatusDonut, ScoreTrendChart } from "@/components/charts";
import { DigestPanel } from "@/components/digest-panel";

export default async function DashboardPage() {
  const me = await getCurrentUser();
  const members = (await getVisibleUsers(me)).filter((u) => u.active);
  const ids = members.map((m) => m.id);
  const manager = await isManager(me);
  const month = monthKey();
  const today = todayKey();
  const sixMonthsAgo = shiftMonth(month, -5);

  const [reviews, trendRows, blockerTasks, todayStandups, recentAudit] = await Promise.all([
    db.query.monthlyReviews.findMany({
      where: and(eq(schema.monthlyReviews.month, month), inArray(schema.monthlyReviews.userId, ids)),
      with: { user: true },
    }),
    db.query.monthlyReviews.findMany({
      where: and(gte(schema.monthlyReviews.month, sixMonthsAgo), inArray(schema.monthlyReviews.userId, ids)),
    }),
    db.query.tasks.findMany({
      where: and(eq(schema.tasks.month, month), inArray(schema.tasks.userId, ids)),
      with: { user: true },
    }),
    db.query.standups.findMany({
      where: and(eq(schema.standups.date, today), inArray(schema.standups.userId, ids)),
    }),
    db.query.auditLog.findMany({ orderBy: [desc(schema.auditLog.createdAt)], limit: 8 }),
  ]);

  const planned = reviews.reduce((a, r) => a + r.tasksPlanned, 0);
  const completed = reviews.reduce((a, r) => a + r.tasksCompleted, 0);
  const scores = reviews.map((r) => Number(r.perfScore)).filter((n) => !Number.isNaN(n) && n > 0);
  const avgScore = scores.length ? scores.reduce((a, b) => a + b, 0) / scores.length : null;
  const blockers = blockerTasks.filter((t) => t.blockers || t.status === "Blocked");
  const attention = reviews.filter((r) => r.status === "Delayed" || r.status === "At Risk");

  const morningPosted = new Set(todayStandups.filter((s) => s.kind === "morning").map((s) => s.userId));
  const eveningPosted = new Set(todayStandups.filter((s) => s.kind === "evening").map((s) => s.userId));

  // trend: avg score per month
  const byMonth = new Map<string, number[]>();
  for (const r of trendRows) {
    const n = Number(r.perfScore);
    if (Number.isNaN(n) || n <= 0) continue;
    byMonth.set(r.month, [...(byMonth.get(r.month) ?? []), n]);
  }
  const trend: { month: string; avg: number | null }[] = [];
  for (let i = 5; i >= 0; i--) {
    const k = shiftMonth(month, -i);
    const arr = byMonth.get(k);
    trend.push({
      month: monthLabel(k).split(" ")[0].slice(0, 3),
      avg: arr?.length ? Number((arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(2)) : null,
    });
  }

  const statusCounts = new Map<string, number>();
  for (const r of reviews) statusCounts.set(r.status, (statusCounts.get(r.status) ?? 0) + 1);

  return (
    <>
      <PageHeader
        title={`Good ${new Date().getHours() < 12 ? "morning" : new Date().getHours() < 17 ? "afternoon" : "evening"}, ${me.name.split(" ")[0]}`}
        subtitle={`${monthLabel(month)} · ${members.length} ${members.length === 1 ? "person" : "people"} in your view`}
        actions={
          manager ? (
            <Link href="/assistant" className="btn-primary">
              Import standup transcript <ArrowRight className="h-4 w-4" />
            </Link>
          ) : undefined
        }
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Active members" value={members.length} />
        <Stat
          label="Avg perf score"
          value={avgScore ? avgScore.toFixed(1) : "—"}
          hint="out of 5"
          tone={avgScore == null ? undefined : avgScore >= 4 ? "good" : avgScore >= 3 ? "warn" : "bad"}
        />
        <Stat label="Tasks completed" value={`${completed}/${planned}`} hint="this month" />
        <Stat
          label="Completion rate"
          value={fmtPct(completionRate(planned, completed))}
          tone={
            completionRate(planned, completed) == null
              ? undefined
              : completionRate(planned, completed)! >= 85
                ? "good"
                : completionRate(planned, completed)! >= 60
                  ? "warn"
                  : "bad"
          }
        />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card className="card-pad lg:col-span-2">
          <h3 className="section-title mb-3">Planned vs completed</h3>
          <PlannedVsCompletedChart
            data={reviews.map((r) => ({
              name: r.user.name.split(" ")[0],
              planned: r.tasksPlanned,
              completed: r.tasksCompleted,
            }))}
          />
        </Card>
        <Card className="card-pad">
          <h3 className="section-title mb-3">Status mix</h3>
          {reviews.length ? (
            <StatusDonut
              data={[...statusCounts.entries()].map(([status, count]) => ({ status, count }))}
            />
          ) : (
            <EmptyState title="No tracker rows yet" hint="Add this month's rows in Monthly Tracker" />
          )}
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card className="card-pad lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="section-title">Today&apos;s standups · {dateLabel(today)}</h3>
            <Link href="/standups" className="text-xs font-medium text-brand-600 hover:underline">
              Open standups →
            </Link>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {members.map((m) => (
              <div key={m.id} className="flex items-center gap-3 rounded-xl border border-line/70 px-3 py-2">
                <Avatar name={m.name} size="sm" />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium">{m.name}</div>
                  <div className="truncate text-[11px] text-neutral-400">{m.roleTitle}</div>
                </div>
                <span title="Morning standup">
                  <Sun className={morningPosted.has(m.id) ? "h-4 w-4 text-amber-500" : "h-4 w-4 text-neutral-200"} />
                </span>
                <span title="Evening standup">
                  <Moon className={eveningPosted.has(m.id) ? "h-4 w-4 text-indigo-500" : "h-4 w-4 text-neutral-200"} />
                </span>
              </div>
            ))}
          </div>
        </Card>

        <div className="flex flex-col gap-4">
          <Card className="card-pad">
            <h3 className="section-title mb-3">Needs attention</h3>
            {attention.length === 0 && blockers.length === 0 ? (
              <div className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-700">
                <CheckCircle2 className="h-4 w-4" /> All clear — no blockers reported.
              </div>
            ) : (
              <ul className="space-y-2.5">
                {attention.map((r) => (
                  <li key={r.id} className="flex items-start gap-2.5 text-sm">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                    <div>
                      <Link href={`/team/${r.userId}`} className="font-medium hover:underline">
                        {r.user.name}
                      </Link>{" "}
                      <StatusBadge status={r.status} />
                      <p className="mt-0.5 text-xs text-neutral-500">{r.remarks ?? "No remarks"}</p>
                    </div>
                  </li>
                ))}
                {blockers.map((t) => (
                  <li key={t.id} className="flex items-start gap-2.5 text-sm">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                    <div>
                      <span className="font-medium">{t.user.name}</span>
                      <span className="text-neutral-500"> · {t.title}</span>
                      <p className="mt-0.5 text-xs text-neutral-500">{t.blockers ?? "Blocked"}</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {manager ? (
            <Card className="card-pad">
              <h3 className="section-title mb-3">AI digest</h3>
              <DigestPanel />
            </Card>
          ) : null}
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Card className="card-pad lg:col-span-2">
          <h3 className="section-title mb-3">Performance trend (6 months)</h3>
          <ScoreTrendChart data={trend} />
        </Card>
        <Card className="card-pad">
          <h3 className="section-title mb-3">Recent activity</h3>
          {recentAudit.length === 0 ? (
            <EmptyState title="No activity yet" />
          ) : (
            <ul className="space-y-2.5">
              {recentAudit.map((a) => (
                <li key={a.id} className="text-xs leading-relaxed">
                  <span className="font-medium text-ink">{a.actorName ?? "System"}</span>{" "}
                  <span className="text-neutral-500">{a.action}</span>
                  {a.viaAi ? (
                    <span className="ml-1 rounded bg-brand-50 px-1 py-0.5 text-[10px] font-medium text-brand-600">AI</span>
                  ) : null}
                  <div className="text-[10px] text-neutral-400">
                    {a.createdAt.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
