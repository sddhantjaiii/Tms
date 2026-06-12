"use client";

import { CalendarDays, ChevronRight, FileText, X } from "lucide-react";
import type { ApiMeeting } from "@/lib/types";
import { cn, dateLabel } from "@/lib/utils";
import { CLASS_LABEL, classDotClass } from "./classification";

function fmtClock(iso: string | null): string {
  if (!iso) return "All day";
  return new Date(iso).toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
}

/** Meetings sorted by their start time (untimed last). */
function byTime(a: ApiMeeting, b: ApiMeeting): number {
  if (a.startsAt && b.startsAt) return a.startsAt.localeCompare(b.startsAt);
  if (a.startsAt) return -1;
  if (b.startsAt) return 1;
  return 0;
}

export function DayPanel({
  date,
  meetings,
  onClose,
  onSelectMeeting,
}: {
  date: string;
  meetings: ApiMeeting[];
  onClose: () => void;
  onSelectMeeting: (m: ApiMeeting) => void;
}) {
  const sorted = [...meetings].sort(byTime);

  return (
    <aside className="card flex h-full min-h-[420px] flex-col overflow-hidden">
      <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3.5">
        <div className="min-w-0">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-brand-600">
            {sorted.length} meeting{sorted.length === 1 ? "" : "s"}
          </div>
          <h3 className="mt-0.5 truncate text-sm font-semibold">{dateLabel(date)}</h3>
        </div>
        <button
          onClick={onClose}
          className="rounded-lg p-1.5 text-neutral-400 transition-colors hover:bg-neutral-100 hover:text-ink"
          aria-label="Close day"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-3">
        {sorted.length === 0 ? (
          <div className="flex flex-col items-center justify-center gap-2 py-12 text-center">
            <CalendarDays className="h-7 w-7 text-neutral-300" />
            <p className="text-sm text-neutral-400">No meetings on this day.</p>
          </div>
        ) : (
          <ul className="space-y-2">
            {sorted.map((m) => (
              <li key={m.id}>
                <button
                  onClick={() => onSelectMeeting(m)}
                  className="group flex w-full items-center gap-3 rounded-xl border border-line px-3 py-2.5 text-left transition-colors hover:border-brand-200 hover:bg-brand-50/40"
                >
                  <span
                    className={cn(
                      "mt-0.5 h-2.5 w-2.5 shrink-0 rounded-full",
                      classDotClass(m.classification)
                    )}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium">
                      {m.subject ?? "Untitled meeting"}
                    </div>
                    <div className="mt-0.5 flex items-center gap-2 text-[11px] text-neutral-400">
                      <span className="tabular-nums">{fmtClock(m.startsAt)}</span>
                      {m.classification ? (
                        <>
                          <span className="text-neutral-300">·</span>
                          <span>{CLASS_LABEL[m.classification] ?? m.classification}</span>
                        </>
                      ) : null}
                      {m.hasTranscript ? (
                        <span className="inline-flex items-center gap-0.5 text-emerald-600">
                          <FileText className="h-3 w-3" /> Transcript
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <ChevronRight className="h-4 w-4 shrink-0 text-neutral-300 transition-colors group-hover:text-brand-500" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </aside>
  );
}
