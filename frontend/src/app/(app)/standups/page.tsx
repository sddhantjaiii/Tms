import Link from "next/link";
import { ChevronLeft, ChevronRight, Sparkles } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { dateLabel, shiftDate, todayKey } from "@/lib/utils";
import { Avatar, Card, PageHeader } from "@/components/ui";
import { StandupForm, TeamMoodTrend } from "@/components/mood-picker";
import type { ApiStandup, ApiUser } from "@/lib/types";

export const metadata = { title: "Standups" };

export default async function StandupsPage({
  searchParams,
}: {
  searchParams: Promise<{ date?: string }>;
}) {
  const sp = await searchParams;
  const date = /^\d{4}-\d{2}-\d{2}$/.test(sp.date ?? "") ? sp.date! : todayKey();
  const me = await getMe();

  const [allUsers, entries] = await Promise.all([
    api<ApiUser[]>("/api/users"),
    api<ApiStandup[]>(`/api/standups?from=${date}&to=${date}`),
  ]);
  const members = allUsers.filter((u) => u.active);

  const byUserKind = new Map(entries.map((s) => [`${s.userId}/${s.kind}`, s]));
  const posted = new Set(entries.map((s) => s.userId));

  return (
    <>
      <PageHeader
        title="Daily Standups"
        subtitle={`${posted.size}/${members.length} posted on ${dateLabel(date)}`}
        actions={
          <div className="flex items-center gap-2">
            {me.isManager ? <TeamMoodTrend /> : null}
            <div className="flex items-center gap-1 rounded-lg border border-line bg-white p-0.5">
              <Link href={`/standups?date=${shiftDate(date, -1)}`} aria-label="Previous day" className="rounded-md p-1.5 hover:bg-neutral-100">
                <ChevronLeft className="h-4 w-4" />
              </Link>
              <span className="min-w-40 px-1 text-center text-sm font-medium">{dateLabel(date)}</span>
              <Link href={`/standups?date=${shiftDate(date, 1)}`} aria-label="Next day" className="rounded-md p-1.5 hover:bg-neutral-100">
                <ChevronRight className="h-4 w-4" />
              </Link>
            </div>
            {date !== todayKey() ? (
              <Link href="/standups" className="btn-ghost">
                Today
              </Link>
            ) : null}
            {me.isManager ? (
              <Link href="/assistant" className="btn-primary">
                <Sparkles className="h-4 w-4" /> Fill from transcript
              </Link>
            ) : null}
          </div>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2">
        {members.map((m) => {
          const editable = m.id === me.user.id || me.user.isAdmin || me.isManager;
          return (
            <Card key={m.id} className="card-pad">
              <div className="mb-3 flex items-center gap-2.5">
                <Avatar name={m.name} size="sm" />
                <div>
                  <div className="text-sm font-medium">{m.name}</div>
                  <div className="text-[11px] text-neutral-500">{m.roleTitle}</div>
                </div>
                {!posted.has(m.id) ? (
                  <span className="ml-auto badge bg-neutral-100 text-neutral-500">not posted</span>
                ) : null}
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <StandupForm
                  userId={m.id}
                  date={date}
                  kind="morning"
                  existing={byUserKind.get(`${m.id}/morning`)}
                  editable={editable}
                />
                <StandupForm
                  userId={m.id}
                  date={date}
                  kind="evening"
                  existing={byUserKind.get(`${m.id}/evening`)}
                  editable={editable}
                />
              </div>
            </Card>
          );
        })}
      </div>
    </>
  );
}
