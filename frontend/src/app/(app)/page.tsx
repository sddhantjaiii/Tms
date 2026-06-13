import Link from "next/link";
import { AlertTriangle, ArrowRight, CheckCircle2, Circle } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { completionRate, fmtPct, monthKey, monthLabel, dateLabel } from "@/lib/utils";
import { Avatar, Card, Stat, StatusBadge, EmptyState } from "@/components/ui";
import { PlannedVsCompletedChart, StatusDonut, ScoreTrendChart } from "@/components/charts";
import { DigestPanel } from "@/components/digest-panel";
import { BriefHero } from "@/components/brief-hero";
import type { ApiBrief, ApiDashboard } from "@/lib/types";

/** Local hour in the app timezone, computed server-side (stable for SSR). */
function appHour(): number {
  const tz = process.env.APP_TIMEZONE ?? "Asia/Kolkata";
  const hour = new Intl.DateTimeFormat("en-US", {
    timeZone: tz,
    hour: "numeric",
    hour12: false,
  }).format(new Date());
  return Number(hour) % 24;
}

export default async function DashboardPage() {
  const me = await getMe();
  const month = monthKey();
  const hour = appHour();
  const kind = hour < 12 ? "morning" : "evening";
  const greeting = `Good ${hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening"}, ${me.user.name.split(" ")[0]}`;
  const [dash, brief] = await Promise.all([
    api<ApiDashboard>(`/api/dashboard?month=${month}`),
    api<ApiBrief | null>(`/api/brief?kind=${kind}`),
  ]);

  const { stats, reviews, trend, blockers, standupsToday, recentAudit } = dash;

  const attention = reviews.filter((r) => r.status === "Delayed" || r.status === "At Risk");

  const statusCounts = new Map<string, number>();
  for (const r of reviews) statusCounts.set(r.status, (statusCounts.get(r.status) ?? 0) + 1);

  return (
    <>
      <BriefHero brief={brief} kind={kind} greeting={greeting} />

      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-neutral-500">
          {monthLabel(month)} · {stats.activeMembers}{" "}
          {stats.activeMembers === 1 ? "person" : "people"} in your view
        </p>
        {me.isManager ? (
          <Link href="/assistant" className="btn-primary">
            Import standup transcript <ArrowRight className="h-4 w-4" />
          </Link>
        ) : null}
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Active members" value={stats.activeMembers} />
        <Stat
          label="Avg perf score"
          value={stats.avgScore ? stats.avgScore.toFixed(1) : "—"}
          hint="out of 5"
          tone={stats.avgScore == null ? undefined : stats.avgScore >= 4 ? "good" : stats.avgScore >= 3 ? "warn" : "bad"}
        />
        <Stat label="Tasks completed" value={`${stats.completed}/${stats.planned}`} hint="this month" />
        <Stat
          label="Completion rate"
          value={fmtPct(stats.completionRate)}
          tone={
            stats.completionRate == null
              ? undefined
              : stats.completionRate >= 85
                ? "good"
                : stats.completionRate >= 60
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
              name: r.userName.split(" ")[0],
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
            <h3 className="section-title">Today&apos;s standups · {dateLabel(standupsToday.date)}</h3>
            <Link href="/standups" className="text-xs font-medium text-brand-600 hover:underline">
              Open standups →
            </Link>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {standupsToday.members.map((m) => (
              <div key={m.id} className="flex items-center gap-3 rounded-xl border border-line/70 px-3 py-2">
                <Avatar name={m.name} size="sm" />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium">{m.name}</div>
                  <div className="truncate text-[11px] text-neutral-500">{m.roleTitle}</div>
                </div>
                <span
                  title={m.morning ? "Morning standup posted" : "Morning standup not posted"}
                  aria-label={m.morning ? "Morning standup posted" : "Morning standup not posted"}
                >
                  {m.morning ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <Circle className="h-4 w-4 text-neutral-300" />
                  )}
                </span>
                <span
                  title={m.evening ? "Evening standup posted" : "Evening standup not posted"}
                  aria-label={m.evening ? "Evening standup posted" : "Evening standup not posted"}
                >
                  {m.evening ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <Circle className="h-4 w-4 text-neutral-300" />
                  )}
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
                  <li key={r.userId} className="flex items-start gap-2.5 text-sm">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                    <div>
                      <Link href={`/team/${r.userId}`} className="font-medium hover:underline">
                        {r.userName}
                      </Link>{" "}
                      <StatusBadge status={r.status} />
                      <p className="mt-0.5 text-xs text-neutral-500">{r.remarks ?? "No remarks"}</p>
                    </div>
                  </li>
                ))}
                {blockers.map((t) => (
                  <li key={t.taskId} className="flex items-start gap-2.5 text-sm">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                    <div>
                      <span className="font-medium">{t.userName}</span>
                      <span className="text-neutral-500"> · {t.title}</span>
                      <p className="mt-0.5 text-xs text-neutral-500">{t.blockers ?? "Blocked"}</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {me.isManager ? (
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
                  <div className="text-[10px] text-neutral-500">
                    {new Date(a.createdAt).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}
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
