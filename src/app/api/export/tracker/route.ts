import { NextRequest, NextResponse } from "next/server";
import { and, eq, inArray } from "drizzle-orm";
import * as XLSX from "xlsx";
import { db, schema } from "@/db";
import { getCurrentUser, getVisibleUsers } from "@/lib/rbac";
import { completionRate, monthKey, monthLabel } from "@/lib/utils";

export const runtime = "nodejs";

export async function GET(req: NextRequest) {
  const me = await getCurrentUser();
  const sp = req.nextUrl.searchParams;
  const month = /^\d{4}-\d{2}-01$/.test(sp.get("month") ?? "") ? sp.get("month")! : monthKey();

  const members = (await getVisibleUsers(me)).filter((u) => u.active);
  const reviews = members.length
    ? await db.query.monthlyReviews.findMany({
        where: and(
          eq(schema.monthlyReviews.month, month),
          inArray(
            schema.monthlyReviews.userId,
            members.map((m) => m.id)
          )
        ),
        with: { user: true },
      })
    : [];

  const header = [
    "Resource Name",
    "Role",
    "Assigned Project",
    "Core Tasks / Key Responsibilities",
    "Allocation %",
    "Current Status",
    "Tasks Planned",
    "Tasks Completed",
    "Perf. Score (1-5)",
    "Completion Rate",
    "Key Blockers / Remarks",
  ];

  const reviewByUser = new Map(reviews.map((r) => [r.userId, r]));
  const rows = members.map((m) => {
    const r = reviewByUser.get(m.id);
    const rate = r ? completionRate(r.tasksPlanned, r.tasksCompleted) : null;
    return [
      m.name,
      m.roleTitle,
      r?.project ?? "",
      r?.coreTasks ?? "",
      (r?.allocationPct ?? m.allocationPct) / 100,
      r?.status ?? "",
      r?.tasksPlanned ?? 0,
      r?.tasksCompleted ?? 0,
      r?.perfScore ? Number(r.perfScore) : "",
      rate != null ? rate / 100 : "",
      r?.remarks ?? "",
    ];
  });

  const planned = reviews.reduce((a, r) => a + r.tasksPlanned, 0);
  const completed = reviews.reduce((a, r) => a + r.tasksCompleted, 0);
  const scores = reviews.map((r) => Number(r.perfScore)).filter((n) => !Number.isNaN(n) && n > 0);

  const aoa = [
    ["IT Team Monthly Resource Allocation & Performance Tracker"],
    [`Reporting Period: ${monthLabel(month)}`],
    [],
    header,
    ...rows,
    [
      "Average / Total",
      "",
      "",
      "",
      "",
      "",
      planned,
      completed,
      scores.length ? Number((scores.reduce((a, b) => a + b, 0) / scores.length).toFixed(2)) : "",
      completionRate(planned, completed) != null ? completionRate(planned, completed)! / 100 : "",
      "",
    ],
  ];

  const ws = XLSX.utils.aoa_to_sheet(aoa);
  ws["!cols"] = [22, 18, 22, 40, 12, 14, 12, 14, 14, 14, 40].map((w) => ({ wch: w }));
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, ws, "Monthly Performance Tracker");
  const buf = XLSX.write(wb, { type: "buffer", bookType: "xlsx" }) as Buffer;

  return new NextResponse(new Uint8Array(buf), {
    headers: {
      "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      "Content-Disposition": `attachment; filename="Pulse_Tracker_${month.slice(0, 7)}.xlsx"`,
    },
  });
}
