import { redirect } from "next/navigation";
import { getMe, api } from "@/lib/api";
import { Card, EmptyState, PageHeader } from "@/components/ui";
import type { ApiAuditEntry } from "@/lib/types";

export const metadata = { title: "Activity Log" };

export default async function AuditPage() {
  const me = await getMe();
  if (!me.isManager) redirect("/");

  const rows = await api<ApiAuditEntry[]>("/api/audit?limit=200");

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
                    {new Date(a.createdAt).toLocaleString("en-US", {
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
