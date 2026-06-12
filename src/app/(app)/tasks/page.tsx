import { and, desc, eq, inArray } from "drizzle-orm";
import { db, schema } from "@/db";
import { getCurrentUser, getVisibleUserIds, getVisibleUsers } from "@/lib/rbac";
import { monthKey, monthLabel } from "@/lib/utils";
import { Avatar, Card, PageHeader, ProgressBar } from "@/components/ui";
import { TaskList, AddTaskForm } from "@/components/task-table";
import { MonthNav } from "@/components/month-nav";

export const metadata = { title: "Tasks" };

export default async function TasksPage({
  searchParams,
}: {
  searchParams: Promise<{ month?: string; member?: string }>;
}) {
  const sp = await searchParams;
  const month = /^\d{4}-\d{2}-01$/.test(sp.month ?? "") ? sp.month! : monthKey();
  const me = await getCurrentUser();
  const members = (await getVisibleUsers(me)).filter((u) => u.active);
  const visibleIds = await getVisibleUserIds(me);
  const manageable = new Set(visibleIds.filter((id) => id !== me.id));

  const filterMember = sp.member && members.some((m) => m.id === sp.member) ? sp.member : null;
  const scopeIds = filterMember ? [filterMember] : members.map((m) => m.id);

  const tasks = scopeIds.length
    ? await db.query.tasks.findMany({
        where: and(eq(schema.tasks.month, month), inArray(schema.tasks.userId, scopeIds)),
        with: { user: true },
        orderBy: [desc(schema.tasks.updatedAt)],
      })
    : [];

  const byMember = new Map<string, typeof tasks>();
  for (const t of tasks) byMember.set(t.userId, [...(byMember.get(t.userId) ?? []), t]);

  return (
    <>
      <PageHeader
        title="Tasks & Deliverables"
        subtitle={`${tasks.length} tasks · ${monthLabel(month)}`}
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
        {(filterMember ? members.filter((m) => m.id === filterMember) : members).map((m) => {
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
                viewerId={me.id}
                managesOwner={(uid) => me.isAdmin || manageable.has(uid)}
              />
              {(m.id === me.id || me.isAdmin || manageable.has(m.id)) && (
                <AddTaskForm userId={m.id} month={month} />
              )}
            </Card>
          );
        })}
      </div>
    </>
  );
}
