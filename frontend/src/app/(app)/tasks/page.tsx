import { getMe, api } from "@/lib/api";
import { monthKey, monthLabel } from "@/lib/utils";
import { Avatar, Card, PageHeader, ProgressBar } from "@/components/ui";
import { TaskList, AddTaskForm } from "@/components/task-table";
import { MonthNav } from "@/components/month-nav";
import type { ApiTask, ApiUser } from "@/lib/types";

export const metadata = { title: "Tasks" };

export default async function TasksPage({
  searchParams,
}: {
  searchParams: Promise<{ month?: string; member?: string }>;
}) {
  const sp = await searchParams;
  const month = /^\d{4}-\d{2}-01$/.test(sp.month ?? "") ? sp.month! : monthKey();
  const me = await getMe();

  const [allUsers, tasks] = await Promise.all([
    api<ApiUser[]>("/api/users"),
    api<ApiTask[]>(`/api/tasks?month=${month}`),
  ]);
  const members = allUsers.filter((u) => u.active);
  const manageable = new Set(members.filter((m) => m.id !== me.user.id).map((m) => m.id));

  const filterMember = sp.member && members.some((m) => m.id === sp.member) ? sp.member : null;
  const scopedMembers = filterMember ? members.filter((m) => m.id === filterMember) : members;
  const scopedTasks = filterMember ? tasks.filter((t) => t.userId === filterMember) : tasks;

  const byMember = new Map<string, ApiTask[]>();
  for (const t of scopedTasks) byMember.set(t.userId, [...(byMember.get(t.userId) ?? []), t]);

  return (
    <>
      <PageHeader
        title="Tasks & Deliverables"
        subtitle={`${scopedTasks.length} tasks · ${monthLabel(month)}`}
        actions={
          <div className="flex items-center gap-2">
            {members.length > 1 ? (
              <div className="flex items-center gap-1 overflow-x-auto">
                <a
                  href={`/tasks?month=${month}`}
                  className={`badge border ${!filterMember ? "border-brand-200 bg-brand-50 text-brand-700" : "border-line bg-white text-neutral-500 hover:bg-neutral-50"}`}
                >
                  Everyone
                </a>
                {members.map((m) => (
                  <a
                    key={m.id}
                    href={`/tasks?month=${month}&member=${m.id}`}
                    className={`badge border ${filterMember === m.id ? "border-brand-200 bg-brand-50 text-brand-700" : "border-line bg-white text-neutral-500 hover:bg-neutral-50"}`}
                  >
                    {m.name.split(" ")[0]}
                  </a>
                ))}
              </div>
            ) : null}
            <MonthNav month={month} basePath="/tasks" extra={filterMember ? `&member=${filterMember}` : ""} />
          </div>
        }
      />

      <div className="space-y-4">
        {scopedMembers.map((m) => {
          const list = byMember.get(m.id) ?? [];
          const avg = list.length
            ? Math.round(list.reduce((a, t) => a + t.percentComplete, 0) / list.length)
            : 0;
          return (
            <Card key={m.id} className="card-pad">
              <div className="mb-3 flex items-center gap-3">
                <Avatar name={m.name} size="sm" />
                <div className="flex-1">
                  <span className="text-sm font-medium">{m.name}</span>
                  <span className="ml-2 text-xs text-neutral-400">
                    {list.length} {list.length === 1 ? "task" : "tasks"}
                  </span>
                </div>
                {list.length ? <ProgressBar value={avg} /> : null}
              </div>
              <TaskList
                tasks={list}
                viewerId={me.user.id}
                managesOwner={(uid) => me.user.isAdmin || manageable.has(uid)}
              />
              {(m.id === me.user.id || me.user.isAdmin || manageable.has(m.id)) && (
                <AddTaskForm userId={m.id} month={month} />
              )}
            </Card>
          );
        })}
      </div>
    </>
  );
}
