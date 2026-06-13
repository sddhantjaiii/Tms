import { Target } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { Avatar, Card, PageHeader } from "@/components/ui";
import { GoalForm } from "@/components/goals/goal-form";
import { GoalList } from "@/components/goals/goal-list";
import type { ApiGoal, ApiUser } from "@/lib/types";

export const metadata = { title: "Goals" };

export default async function GoalsPage() {
  const me = await getMe();

  // My own goals always; my direct reports' goals if I manage anyone.
  const myGoals = await api<ApiGoal[]>("/api/goals");

  const reports = me.isManager
    ? (await api<ApiUser[]>("/api/users")).filter(
        (u) => u.active && u.managerId === me.user.id && u.id !== me.user.id
      )
    : [];

  const reportGoals = await Promise.all(
    reports.map(async (r) => ({
      user: r,
      goals: await api<ApiGoal[]>(`/api/goals?ownerId=${r.id}`),
    }))
  );

  return (
    <>
      <PageHeader
        title="Goals & OKRs"
        subtitle="Set goals, track progress, and check in — yours and your team's."
      />

      <div className="grid items-start gap-4 lg:grid-cols-5">
        <div className="space-y-4 lg:col-span-3">
          <Card className="card-pad">
            <h3 className="section-title mb-4 flex items-center gap-2">
              <Target className="h-4 w-4 text-brand-600" /> My goals
            </h3>
            <GoalList
              goals={myGoals}
              canCheckin
              isOwner
              emptyHint="Add your first goal to start tracking progress"
            />
          </Card>

          {reportGoals.map(({ user, goals }) => (
            <Card key={user.id} className="card-pad">
              <h3 className="section-title mb-4 flex items-center gap-2.5">
                <Avatar name={user.name} size="sm" />
                <span>
                  {user.name.split(" ")[0]}&rsquo;s goals
                  <span className="ml-1.5 font-normal text-neutral-400">{user.roleTitle}</span>
                </span>
              </h3>
              <GoalList
                goals={goals}
                canCheckin
                isOwner={false}
                emptyHint={`${user.name.split(" ")[0]} hasn't set any goals yet`}
              />
            </Card>
          ))}
        </div>

        <div className="lg:col-span-2 lg:sticky lg:top-7 lg:self-start">
          <Card className="card-pad">
            <h3 className="section-title mb-4">New goal</h3>
            <GoalForm />
          </Card>
        </div>
      </div>
    </>
  );
}
