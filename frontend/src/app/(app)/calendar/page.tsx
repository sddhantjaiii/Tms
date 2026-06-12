import { redirect } from "next/navigation";
import { CalendarDays } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { Card, PageHeader, EmptyState, StatusBadge } from "@/components/ui";
import { MeetingImport } from "@/components/meeting-import";
import type { ApiMeeting } from "@/lib/types";

export const metadata = { title: "Calendar" };

const CLASS_LABEL: Record<string, string> = {
  standup: "Standup", one_on_one: "1:1", leadership: "Leadership",
  project: "Project", other: "Other",
};

export default async function CalendarPage() {
  const me = await getMe();
  if (!me.isManager) redirect("/");
  const meetings = await api<ApiMeeting[]>("/api/meetings");

  return (
    <>
      <PageHeader title="Calendar" subtitle="Meetings and transcripts" />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="card-pad lg:col-span-2">
          <h3 className="section-title mb-3">Recent meetings</h3>
          {meetings.length === 0 ? (
            <EmptyState title="No meetings yet" hint="Import a transcript to get started" />
          ) : (
            <ul className="space-y-2">
              {meetings.map((m) => (
                <li key={m.id} className="flex items-center gap-3 rounded-xl border border-line px-3 py-2">
                  <CalendarDays className="h-4 w-4 shrink-0 text-brand-600" />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium">{m.subject ?? "Untitled meeting"}</div>
                    <div className="text-[11px] text-neutral-400">
                      {m.ownerName}{m.startsAt ? ` · ${new Date(m.startsAt).toLocaleDateString()}` : ""}
                    </div>
                  </div>
                  {m.classification ? <StatusBadge status={CLASS_LABEL[m.classification] ?? m.classification} /> : null}
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card className="card-pad">
          <h3 className="section-title mb-3">Import a transcript</h3>
          <MeetingImport />
        </Card>
      </div>
    </>
  );
}
