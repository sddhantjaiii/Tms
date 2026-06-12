import { redirect } from "next/navigation";
import { getMe, api } from "@/lib/api";
import { PageHeader } from "@/components/ui";
import { MonthGrid } from "@/components/calendar/month-grid";
import { monthKey } from "@/lib/utils";
import type { ApiCalendarDay } from "@/lib/types";

export const metadata = { title: "Calendar" };

export default async function CalendarPage() {
  const me = await getMe();
  if (!me.isManager) redirect("/");

  const month = monthKey();
  const days = await api<ApiCalendarDay[]>(`/api/calendar?month=${month}`);

  return (
    <>
      <PageHeader title="Calendar" subtitle="Meetings and transcripts across your team" />
      <MonthGrid initialMonth={month} initialDays={days} />
    </>
  );
}
