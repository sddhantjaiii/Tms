import Link from "next/link";
import { getMe, api } from "@/lib/api";
import { monthKey } from "@/lib/utils";
import { Avatar, Card, PageHeader, ScorePill, StatusBadge } from "@/components/ui";
import { OrgChart } from "@/components/org-chart";
import type { ApiUser, ApiReview } from "@/lib/types";

export const metadata = { title: "Team" };

export default async function TeamPage() {
  const me = await getMe();
  const month = monthKey();

  const [allUsers, reviews] = await Promise.all([
    api<ApiUser[]>("/api/users"),
    api<ApiReview[]>(`/api/reviews?month=${month}`),
  ]);
  const active = allUsers.filter((u) => u.active);
  const reviewByUser = new Map(reviews.map((r) => [r.userId, r]));

  return (
    <>
      <PageHeader
        title="Team"
        subtitle="Everyone visible to you through your reporting line"
      />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {active.map((m) => {
          const r = reviewByUser.get(m.id);
          return (
            <Link key={m.id} href={`/team/${m.id}`}>
              <Card className="card-pad h-full transition-shadow hover:shadow-pop">
                <div className="flex items-start gap-3">
                  <Avatar name={m.name} />
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-medium">
                      {m.name}
                      {m.id === me.user.id ? <span className="ml-1.5 text-xs text-neutral-400">(you)</span> : null}
                    </div>
                    <div className="truncate text-xs text-neutral-500">{m.roleTitle}</div>
                  </div>
                  {r ? <ScorePill score={r.perfScore} /> : null}
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-neutral-500">
                  {r ? <StatusBadge status={r.status} /> : <span className="badge bg-neutral-100 text-neutral-500">No tracker row</span>}
                  {m.projectName ? <span className="truncate">{m.projectName}</span> : null}
                </div>
                {r ? (
                  <div className="mt-2 text-xs text-neutral-400">
                    {r.tasksCompleted}/{r.tasksPlanned} tasks this month
                    {m.managerName ? <> · reports to {m.managerName.split(" ")[0]}</> : " · top of chain"}
                  </div>
                ) : null}
              </Card>
            </Link>
          );
        })}
      </div>

      <Card className="card-pad mt-6">
        <h3 className="section-title mb-4">Org chart (your subtree)</h3>
        <OrgChart members={active} rootId={me.user.isAdmin ? null : me.user.id} />
      </Card>
    </>
  );
}
