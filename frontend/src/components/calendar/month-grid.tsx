"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CalendarRange,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Plus,
} from "lucide-react";
import type { ApiCalendarDay, ApiMeeting } from "@/lib/types";
import {
  cn,
  monthKey as monthKeyOf,
  monthLabel,
  shiftMonth,
  shiftDate,
  todayKey,
} from "@/lib/utils";
import {
  CLASS_LABEL,
  CLASS_ORDER,
  classChipClass,
  classDotClass,
} from "./classification";
import { DayPanel } from "./day-panel";
import { MeetingDetail } from "./meeting-detail";
import { ImportModal } from "./import-modal";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

type View = "month" | "week";

// ── date helpers (Sunday-start, all on YYYY-MM-DD strings) ──────────────
function parse(key: string): Date {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(y, m - 1, d);
}
function keyOf(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate()
  ).padStart(2, "0")}`;
}
/** Sunday that begins the week containing `key`. */
function weekStart(key: string): string {
  const d = parse(key);
  return keyOf(new Date(d.getFullYear(), d.getMonth(), d.getDate() - d.getDay()));
}
/** All grid weeks (6 rows of 7) covering the month of `monthKey`. */
function monthMatrix(monthKey: string): string[][] {
  const first = parse(monthKey);
  const start = parse(weekStart(monthKey));
  const weeks: string[][] = [];
  const cursor = new Date(start);
  // 6 rows always — keeps the grid height stable, Outlook-style.
  for (let w = 0; w < 6; w++) {
    const row: string[] = [];
    for (let i = 0; i < 7; i++) {
      row.push(keyOf(cursor));
      cursor.setDate(cursor.getDate() + 1);
    }
    weeks.push(row);
  }
  // Trim a trailing empty week that belongs entirely to the next month.
  const last = weeks[weeks.length - 1];
  if (parse(last[0]).getMonth() !== first.getMonth()) {
    const prev = weeks[weeks.length - 2];
    if (parse(prev[6]).getMonth() !== first.getMonth()) weeks.pop();
  }
  return weeks;
}
function weekRow(anchor: string): string[] {
  const start = parse(weekStart(anchor));
  const row: string[] = [];
  const cursor = new Date(start);
  for (let i = 0; i < 7; i++) {
    row.push(keyOf(cursor));
    cursor.setDate(cursor.getDate() + 1);
  }
  return row;
}

const SORT_BY_TIME = (a: ApiMeeting, b: ApiMeeting) => {
  if (a.startsAt && b.startsAt) return a.startsAt.localeCompare(b.startsAt);
  if (a.startsAt) return -1;
  if (b.startsAt) return 1;
  return 0;
};

export function MonthGrid({
  initialMonth,
  initialDays,
}: {
  initialMonth: string;
  initialDays: ApiCalendarDay[];
}) {
  const today = todayKey();
  const [month, setMonth] = useState(initialMonth);
  const [view, setView] = useState<View>("month");
  // The anchor day drives the week view (defaults to today if in-month, else the 1st).
  const [weekAnchor, setWeekAnchor] = useState(() =>
    today.slice(0, 7) === initialMonth.slice(0, 7) ? today : initialMonth
  );
  const [days, setDays] = useState<ApiCalendarDay[]>(initialDays);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [openDay, setOpenDay] = useState<string | null>(null);
  const [openMeeting, setOpenMeeting] = useState<ApiMeeting | null>(null);
  const [importing, setImporting] = useState(false);

  // Map day -> meetings for O(1) cell lookups.
  const byDate = useMemo(() => {
    const m = new Map<string, ApiMeeting[]>();
    for (const d of days) m.set(d.date, d.meetings);
    return m;
  }, [days]);

  const fetchMonth = useCallback(async (mk: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`/api/calendar?month=${mk}`, { cache: "no-store" });
      if (!res.ok) throw new Error(`Couldn't load calendar (${res.status})`);
      setDays((await res.json()) as ApiCalendarDay[]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't load calendar");
      setDays([]);
    } finally {
      setLoading(false);
    }
  }, []);

  // The SSR payload already covers `initialMonth`; only fetch when it changes.
  const loadedMonth = useRef(initialMonth);
  useEffect(() => {
    if (month === loadedMonth.current) return;
    loadedMonth.current = month;
    void fetchMonth(month);
  }, [month, fetchMonth]);

  function go(delta: number) {
    setOpenDay(null);
    if (view === "week") {
      const next = shiftDate(weekAnchor, delta * 7);
      setWeekAnchor(next);
      const nextMonth = monthKeyOf(parse(next));
      if (nextMonth !== month) setMonth(nextMonth);
    } else {
      const next = shiftMonth(month, delta);
      setMonth(next);
      setWeekAnchor(next);
    }
  }

  function goToday() {
    setOpenDay(null);
    const mk = monthKeyOf(parse(today));
    setMonth(mk);
    setWeekAnchor(today);
  }

  function switchView(v: View) {
    setOpenDay(null);
    if (v === "week") {
      // Anchor the week to today if it's in the visible month, else the 1st.
      setWeekAnchor(today.slice(0, 7) === month.slice(0, 7) ? today : month);
    }
    setView(v);
  }

  const rows = view === "week" ? [weekRow(weekAnchor)] : monthMatrix(month);
  const headerLabel =
    view === "week"
      ? `Week of ${parse(weekStart(weekAnchor)).toLocaleDateString(undefined, {
          month: "short",
          day: "numeric",
        })}`
      : monthLabel(month);

  const selectedMeetings = openDay ? byDate.get(openDay) ?? [] : [];

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
      {/* Calendar surface */}
      <div className="card overflow-hidden">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
          <div className="flex items-center gap-2">
            <div className="flex items-center rounded-lg border border-line">
              <button
                onClick={() => go(-1)}
                className="rounded-l-lg px-2 py-1.5 text-neutral-500 transition-colors hover:bg-neutral-50 hover:text-ink"
                aria-label="Previous"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button
                onClick={() => go(1)}
                className="rounded-r-lg border-l border-line px-2 py-1.5 text-neutral-500 transition-colors hover:bg-neutral-50 hover:text-ink"
                aria-label="Next"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
            <button onClick={goToday} className="btn-ghost px-3 py-1.5 text-xs">
              Today
            </button>
            <h2 className="ml-1 text-base font-semibold tracking-tight tabular-nums">
              {headerLabel}
            </h2>
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin text-neutral-400" />
            ) : null}
          </div>

          <div className="flex items-center gap-1 rounded-lg bg-neutral-100 p-1">
            {(["month", "week"] as const).map((v) => (
              <button
                key={v}
                onClick={() => switchView(v)}
                className={cn(
                  "rounded-md px-3 py-1 text-xs font-medium capitalize transition-colors",
                  view === v ? "bg-white text-ink shadow-card" : "text-neutral-500"
                )}
              >
                {v}
              </button>
            ))}
          </div>
        </div>

        {/* Weekday header */}
        <div className="grid grid-cols-7 border-b border-line bg-neutral-50/60">
          {WEEKDAYS.map((d) => (
            <div
              key={d}
              className="px-2 py-2 text-center text-[11px] font-semibold uppercase tracking-wider text-neutral-400"
            >
              {d}
            </div>
          ))}
        </div>

        {error ? (
          <div className="px-4 py-3">
            <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
              {error}
            </p>
          </div>
        ) : null}

        {/* Grid */}
        <div className="grid grid-cols-7">
          {rows.flat().map((dk) => {
            const inMonth = view === "week" || dk.slice(0, 7) === month.slice(0, 7);
            const isToday = dk === today;
            const isOpen = dk === openDay;
            const meetings = (byDate.get(dk) ?? [])
              .slice()
              .sort(SORT_BY_TIME);
            const shown = meetings.slice(0, view === "week" ? 4 : 2);
            const extra = meetings.length - shown.length;
            const dayNum = parse(dk).getDate();

            return (
              <button
                key={dk}
                onClick={() => setOpenDay(dk)}
                className={cn(
                  "flex flex-col gap-1 border-b border-r border-line/70 p-1.5 text-left align-top transition-colors",
                  view === "week" ? "min-h-[260px]" : "min-h-[104px]",
                  inMonth ? "bg-white hover:bg-brand-50/40" : "bg-neutral-50/50",
                  isOpen && "ring-2 ring-inset ring-brand-400"
                )}
              >
                <div className="flex items-center justify-between px-0.5">
                  <span
                    className={cn(
                      "flex h-6 w-6 items-center justify-center rounded-full text-xs tabular-nums",
                      isToday
                        ? "bg-brand-600 font-semibold text-white"
                        : inMonth
                          ? "text-neutral-600"
                          : "text-neutral-300"
                    )}
                  >
                    {dayNum}
                  </span>
                  {meetings.length > 0 ? (
                    <span className="text-[10px] font-medium tabular-nums text-neutral-300">
                      {meetings.length}
                    </span>
                  ) : null}
                </div>

                <div className="flex flex-1 flex-col gap-1 overflow-hidden">
                  {shown.map((m) => (
                    <span
                      key={m.id}
                      onClick={(e) => {
                        e.stopPropagation();
                        setOpenMeeting(m);
                      }}
                      role="button"
                      tabIndex={-1}
                      title={`${m.subject ?? "Untitled"}${
                        m.classification ? ` · ${CLASS_LABEL[m.classification] ?? m.classification}` : ""
                      }`}
                      className={cn(
                        "flex items-center gap-1 truncate rounded-md px-1.5 py-0.5 text-[11px] font-medium transition-colors hover:brightness-95",
                        classChipClass(m.classification)
                      )}
                    >
                      <span
                        className={cn(
                          "h-1.5 w-1.5 shrink-0 rounded-full",
                          classDotClass(m.classification)
                        )}
                      />
                      <span className="truncate">
                        {m.subject ?? "Untitled meeting"}
                      </span>
                    </span>
                  ))}
                  {extra > 0 ? (
                    <span className="px-1.5 text-[11px] font-medium text-brand-600">
                      +{extra} more
                    </span>
                  ) : null}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Side rail: legend + add, or the open day */}
      <div className="flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <span className="section-title">Calendar</span>
          <button
            onClick={() => setImporting(true)}
            className="btn-primary px-3 py-1.5 text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> Add / import
          </button>
        </div>

        {openDay ? (
          <DayPanel
            date={openDay}
            meetings={selectedMeetings}
            onClose={() => setOpenDay(null)}
            onSelectMeeting={(m) => setOpenMeeting(m)}
          />
        ) : (
          <div className="card card-pad">
            <div className="mb-3 flex items-center gap-2 text-sm font-medium text-neutral-600">
              <CalendarRange className="h-4 w-4 text-brand-600" /> Meeting types
            </div>
            <ul className="space-y-2">
              {CLASS_ORDER.map((c) => (
                <li key={c} className="flex items-center gap-2 text-sm text-neutral-600">
                  <span className={cn("h-2.5 w-2.5 rounded-full", classDotClass(c))} />
                  {CLASS_LABEL[c]}
                </li>
              ))}
            </ul>
            <p className="mt-4 text-xs leading-relaxed text-neutral-400">
              Click any day to see its meetings, or a chip to open the full meeting.
            </p>
          </div>
        )}
      </div>

      {openMeeting ? (
        <MeetingDetail meeting={openMeeting} onClose={() => setOpenMeeting(null)} />
      ) : null}
      {importing ? <ImportModal onClose={() => setImporting(false)} /> : null}
    </div>
  );
}
