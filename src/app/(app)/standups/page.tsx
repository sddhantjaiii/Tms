import Link from "next/link";
import { and, eq, inArray } from "drizzle-orm";
import { ChevronLeft, ChevronRight, Moon, Sparkles, Sun } from "lucide-react";
import { db, schema } from "@/db";
import { getCurrentUser, getVisibleUsers, getVisibleUserIds, isManager } from "@/lib/rbac";
import { upsertStandup } from "@/app/actions";
import { dateLabel, shiftDate, todayKey } from "@/lib/utils";
import { Avatar, Card, PageHeader } from "@/components/ui";
import type { Standup } from "@/db/schema";

export const metadata = { title: "Standups" };

function StandupForm({
  userId,
  date,
  kind,
  existing,
  editable,
}: {
  userId: string;
  date: string;
  kind: "morning" | "evening";
  existing?: Standup;
  editable: boolean;
}) {
  const labels =
    kind === "morning"
      ? { a: "Since last standup", b: "Today's plan" }
      : { a: "Done today", b: "Tomorrow's plan" };
  return (
    <form action={upsertStandup} className="flex h-full flex-col gap-2">
      <input type="hidden" name="userId" value={userId} />
      <input type="hidden" name="date" value={date} />
      <input type="hidden" name="kind" value={kind} />
      <div className="flex items-center gap-1.5 text-xs font-semibold text-neutral-500">
        {kind === "morning" ? (
          <Sun className="h-3.5 w-3.5 text-amber-500" />
        ) : (
          <Moon className="h-3.5 w-3.5 text-indigo-500" />
        )}
        {kind === "morning" ? "Morning" : "Evening"}
        {existing?.source === "ai" ? (
          <span className="rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-medium text-brand-600">from transcript</span>
        ) : null}
      </div>
      <textarea
        name="yesterday"
        rows={2}
        placeholder={labels.a}
        defaultValue={existing?.yesterday ?? ""}
        disabled={!editable}
        className="input text-xs"
      />
      <textarea
        name="today"
        rows={2}
        placeholder={labels.b}
        defaultValue={existing?.today ?? ""}
        disabled={!editable}
        className="input text-xs"
      />
      <textarea
        name="blockers"
        rows={1}
        placeholder="Blockers (leave empty if none)"
        defaultValue={existing?.blockers ?? ""}
        disabled={!editable}
        className="input text-xs"
      />
      {editable ? (
        <button className="btn-ghost self-end px-3 py-1 text-xs">{existing ? "Update" : "Save"}</button>
      ) : null}
    </form>
  );
}

export default async function StandupsPage({
  searchParams,
}: {
  searchParams: Promise<{ date?: string }>;
}) {
  const sp = await searchParams;
  const date = /^\d{4}-\d{2}-\d{2}$/.test(sp.date ?? "") ? sp.date! : todayKey();
  const me = await getCurrentUser();
  const members = (await getVisibleUsers(me)).filter((u) => u.active);
  const visibleIds = await getVisibleUserIds(me);
  const manager = await isManager(me);

  const entries = members.length
    ? await db.query.standups.findMany({
        where: and(
          eq(schema.standups.date, date),
          inArray(
            schema.standups.userId,
            members.map((m) => m.id)
          )
        ),
      })
    : [];
  const byUserKind = new Map(entries.map((s) => [`${s.userId}/${s.kind}`, s]));
  const posted = new Set(entries.map((s) => s.userId));

  return (
    <>
      <PageHeader
        title="Daily Standups"
        subtitle={`${posted.size}/${members.length} posted on ${dateLabel(date)}`}
        actions={
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1 rounded-lg border border-line bg-white p-0.5">
              <Link href={`/standups?date=${shiftDate(date, -1)}`} className="rounded-md p-1.5 hover:bg-neutral-100">
                <ChevronLeft className="h-4 w-4" />
              </Link>
              <span className="min-w-40 px-1 text-center text-sm font-medium">{dateLabel(date)}</span>
              <Link href={`/standups?date=${shiftDate(date, 1)}`} className="rounded-md p-1.5 hover:bg-neutral-100">
                <ChevronRight className="h-4 w-4" />
              </Link>
            </div>
            {date !== todayKey() ? (
              <Link href="/standups" className="btn-ghost">
                Today
              </Link>
            ) : null}
            {manager ? (
              <Link href="/assistant" className="btn-primary">
                <Sparkles className="h-4 w-4" /> Fill from transcript
              </Link>
            ) : null}
          </div>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2">
        {members.map((m) => {
          const editable = m.id === me.id || me.isAdmin || (visibleIds.includes(m.id) && m.id !== me.id && manager);
          return (
            <Card key={m.id} className="card-pad">
              <div className="mb-3 flex items-center gap-2.5">
                <Avatar name={m.name} size="sm" />
                <div>
                  <div className="text-sm font-medium">{m.name}</div>
                  <div className="text-[11px] text-neutral-400">{m.roleTitle}</div>
                </div>
                {!posted.has(m.id) ? (
                  <span className="ml-auto badge bg-neutral-100 text-neutral-400">not posted</span>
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
