import { getMe, api } from "@/lib/api";
import { Copy, Download } from "lucide-react";
import { copyTrackerFromPreviousMonth, upsertMonthlyReview } from "@/app/actions";
import { completionRate, fmtPct, monthKey, monthLabel } from "@/lib/utils";
import { Card, PageHeader, ScorePill, StatusBadge } from "@/components/ui";
import { MONTHLY_STATUSES } from "@/lib/types";
import { MonthNav } from "@/components/month-nav";
import { UtilizationBar } from "@/components/utilization-bar";
import { SubmitButton } from "@/components/submit-button";
import type { ApiUser, ApiReview, ApiUtilization } from "@/lib/types";

export const metadata = { title: "Monthly Tracker" };

export default async function TrackerPage({
  searchParams,
}: {
  searchParams: Promise<{ month?: string }>;
}) {
  const sp = await searchParams;
  const month = /^\d{4}-\d{2}-01$/.test(sp.month ?? "") ? sp.month! : monthKey();
  const me = await getMe();

  const [allUsers, reviews] = await Promise.all([
    api<ApiUser[]>("/api/users"),
    api<ApiReview[]>(`/api/reviews?month=${month}`),
  ]);
  const members = allUsers.filter((u) => u.active);
  const reviewByUser = new Map(reviews.map((r) => [r.userId, r]));

  // Derived utilization per visible member (scoped server-side: self or manager-of).
  // Tolerate per-member failures so one out-of-scope row never breaks the table.
  const utilPairs = await Promise.all(
    members.map(async (m): Promise<[string, ApiUtilization | null]> => {
      try {
        return [m.id, await api<ApiUtilization>(`/api/utilization?userId=${m.id}&month=${month}`)];
      } catch {
        return [m.id, null];
      }
    })
  );
  const utilByUser = new Map(utilPairs);

  const totals = reviews.reduce(
    (acc, r) => {
      acc.planned += r.tasksPlanned;
      acc.completed += r.tasksCompleted;
      if (r.perfScore != null && r.perfScore > 0) {
        acc.scoreSum += r.perfScore;
        acc.scoreN += 1;
      }
      return acc;
    },
    { planned: 0, completed: 0, scoreSum: 0, scoreN: 0 }
  );

  const manager = me.isManager;

  return (
    <>
      <PageHeader
        title="Monthly Performance Tracker"
        subtitle="Resource allocation, output and performance — the live version of your Excel"
        actions={
          <div className="flex items-center gap-2">
            <MonthNav month={month} basePath="/tracker" />
            {manager ? (
              <form action={copyTrackerFromPreviousMonth}>
                <input type="hidden" name="month" value={month} />
                <button className="btn-ghost" title="Copy structure from previous month">
                  <Copy className="h-4 w-4" /> Start from last month
                </button>
              </form>
            ) : null}
            <a href={`/api/reviews/export?month=${month}`} className="btn-primary">
              <Download className="h-4 w-4" /> Export .xlsx
            </a>
          </div>
        }
      />

      <Card className="overflow-x-auto">
        {/* Each row's editable inputs bind to its per-row form (rendered in the Save
            cell) via the `form` attribute; the SubmitButton lives inside that form so it
            can track submission state with useFormStatus. */}
        <table className="table-base min-w-[1080px]">
          <thead>
            <tr>
              <th>Resource</th>
              <th>Role</th>
              <th>Project</th>
              <th>Alloc %</th>
              <th className="min-w-44">Derived</th>
              <th>Status</th>
              <th>Planned</th>
              <th>Completed</th>
              <th>Rate</th>
              <th>Score</th>
              <th className="min-w-56">Key blockers / remarks</th>
              {manager ? <th /> : null}
            </tr>
          </thead>
          <tbody>
            {members.map((m) => {
              const r = reviewByUser.get(m.id);
              const rate = r ? completionRate(r.tasksPlanned, r.tasksCompleted) : null;
              if (!manager) {
                return (
                  <tr key={m.id}>
                    <td className="font-medium">{m.name}</td>
                    <td className="text-neutral-500">{m.roleTitle}</td>
                    <td className="text-neutral-500">{r?.project ?? m.projectName ?? "—"}</td>
                    <td className="tabular-nums">{r?.allocationPct ?? m.allocationPct}%</td>
                    <td>
                      <UtilizationBar util={utilByUser.get(m.id) ?? null} />
                    </td>
                    <td>{r ? <StatusBadge status={r.status} /> : "—"}</td>
                    <td className="tabular-nums">{r?.tasksPlanned ?? "—"}</td>
                    <td className="tabular-nums">{r?.tasksCompleted ?? "—"}</td>
                    <td className="tabular-nums">{fmtPct(rate)}</td>
                    <td>
                      <ScorePill score={r?.perfScore ?? null} />
                    </td>
                    <td className="text-xs text-neutral-500">{r?.remarks ?? "—"}</td>
                  </tr>
                );
              }
              const fid = `row-${m.id}`;
              return (
                <tr key={m.id} className="align-middle">
                  <td className="font-medium">{m.name}</td>
                  <td className="text-neutral-500">{m.roleTitle}</td>
                  <td>
                    <input form={fid} name="project" defaultValue={r?.project ?? m.projectName ?? ""} title={r?.project ?? m.projectName ?? ""} className="input-bare w-44" placeholder="Project" />
                    <input form={fid} type="hidden" name="coreTasks" defaultValue={r?.coreTasks ?? ""} />
                  </td>
                  <td>
                    <input form={fid} name="allocationPct" type="number" min={0} max={100} defaultValue={r?.allocationPct ?? 100} className="input-bare w-16 text-right tabular-nums" />
                  </td>
                  <td>
                    <UtilizationBar util={utilByUser.get(m.id) ?? null} />
                  </td>
                  <td>
                    <select form={fid} name="status" defaultValue={r?.status ?? "On Track"} className="input w-32 py-1">
                      {MONTHLY_STATUSES.map((s) => (
                        <option key={s}>{s}</option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <input form={fid} name="tasksPlanned" type="number" min={0} defaultValue={r?.tasksPlanned ?? 0} className="input-bare w-14 text-right tabular-nums" />
                  </td>
                  <td>
                    <input form={fid} name="tasksCompleted" type="number" min={0} defaultValue={r?.tasksCompleted ?? 0} className="input-bare w-14 text-right tabular-nums" />
                  </td>
                  <td className="tabular-nums text-neutral-500">{fmtPct(rate)}</td>
                  <td>
                    <input form={fid} name="perfScore" type="number" step="0.1" min={1} max={5} defaultValue={r?.perfScore ?? ""} placeholder="—" className="input-bare w-14 text-right tabular-nums" />
                  </td>
                  <td>
                    <input form={fid} name="remarks" defaultValue={r?.remarks ?? ""} placeholder="Remarks / blockers" className="input-bare w-full min-w-52 text-xs" />
                  </td>
                  <td>
                    <form id={fid} action={upsertMonthlyReview}>
                      <input type="hidden" name="userId" value={m.id} />
                      <input type="hidden" name="month" value={month} />
                      <SubmitButton className="btn-ghost" pendingText="Saving…">
                        Save
                      </SubmitButton>
                    </form>
                  </td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="bg-neutral-50/60 font-medium">
              <td className="px-3 py-2.5">Average / Total</td>
              <td colSpan={5} />
              <td className="px-3 py-2.5 tabular-nums">{totals.planned}</td>
              <td className="px-3 py-2.5 tabular-nums">{totals.completed}</td>
              <td className="px-3 py-2.5 tabular-nums">{fmtPct(completionRate(totals.planned, totals.completed))}</td>
              <td className="px-3 py-2.5">
                <ScorePill score={totals.scoreN ? (totals.scoreSum / totals.scoreN).toFixed(2) : null} />
              </td>
              <td colSpan={manager ? 2 : 1} />
            </tr>
          </tfoot>
        </table>
      </Card>

      <p className="mt-3 text-xs text-neutral-500">
        {manager
          ? `Tip: "Start from last month" copies each member's project & allocation into ${monthLabel(month)} so you only fill in outcomes.`
          : "You see your own row. Managers see and edit their whole reporting line."}
      </p>
    </>
  );
}
