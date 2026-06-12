import { redirect } from "next/navigation";
import { desc } from "drizzle-orm";
import { db, schema } from "@/db";
import { getCurrentUser, isManager } from "@/lib/rbac";
import { Card, EmptyState, PageHeader } from "@/components/ui";

export const metadata = { title: "Activity Log" };

export default async function AuditPage() {
  const me = await getCurrentUser();
  if (!(await isManager(me))) redirect("/");

  const rows = await db.query.auditLog.findMany({
    orderBy: [desc(schema.auditLog.createdAt)],
    limit: 150,
  });

  return (
    <>
      <PageHeader
        title="Activity Log"
        subtitle="Every change in one place — including which ones came from AI-parsed transcripts"
      />
      <Card className="overflow-x-auto">
        {rows.length === 0 ? (
          <div className="p-5">
            <EmptyState title="No activity yet" />
          </div>
        ) : (
          <table className="table-base">
            <thead>
              <tr>
                <th>When</th>
                <th>Who</th>
                <th>Action</th>
                <th>Entity</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.id}>
                  <td className="whitespace-nowrap text-xs text-neutral-400">
                    {a.createdAt.toLocaleString("en-US", {
                      month: "short",
                      day: "numeric",
                      hour: "numeric",
                      minute: "2-digit",
                    })}
                  </td>
                  <td className="whitespace-nowrap text-xs font-medium">
                    {a.actorName ?? "System"}
                    {a.viaAi ? (
                      <span className="ml-1.5 rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-medium text-brand-600">
                        AI
                      </span>
                    ) : null}
                  </td>
                  <td className="text-xs">{a.action}</td>
                  <td className="text-xs text-neutral-500">
                    {a.entity}
                    {a.entityId ? <span className="text-neutral-300"> · {a.entityId.slice(0, 8)}</span> : null}
                  </td>
                  <td className="max-w-md truncate text-xs text-neutral-400">
                    {a.detail ? JSON.stringify(a.detail).slice(0, 120) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
