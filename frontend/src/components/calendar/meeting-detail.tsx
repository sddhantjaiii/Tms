"use client";

import { useEffect, useState } from "react";
import {
  CalendarDays,
  Clock,
  FileText,
  Loader2,
  Users,
  X,
  ListChecks,
} from "lucide-react";
import type { ApiMeeting } from "@/lib/types";
import { cn } from "@/lib/utils";
import { CLASS_LABEL, classDotClass, classChipClass } from "./classification";

/** Detailed payload from GET /api/meetings/{id}. */
type MeetingDetail = {
  id: string;
  subject: string | null;
  classification: string | null;
  startsAt: string | null;
  attendees: string[] | null;
  summary: string | null;
  transcriptId: string | null;
  proposalCount: number;
  source: string;
  status: string;
};

function fmtTime(iso: string | null): string {
  if (!iso) return "Time not set";
  const d = new Date(iso);
  return d.toLocaleString(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function MeetingDetail({
  meeting,
  onClose,
}: {
  meeting: ApiMeeting;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<MeetingDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    fetch(`/api/meetings/${meeting.id}`, { cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) throw new Error(`Couldn't load meeting (${res.status})`);
        return (await res.json()) as MeetingDetail;
      })
      .then((d) => {
        if (alive) setDetail(d);
      })
      .catch((e: unknown) => {
        if (alive) setError(e instanceof Error ? e.message : "Couldn't load meeting");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [meeting.id]);

  const cls = detail?.classification ?? meeting.classification;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-ink/30 backdrop-blur-[2px]"
        onClick={onClose}
        aria-hidden
      />
      <div
        role="dialog"
        aria-modal="true"
        className="relative z-10 flex max-h-[85vh] w-full max-w-lg flex-col overflow-hidden rounded-2xl border border-line bg-white shadow-pop"
      >
        <div className="flex items-start gap-3 border-b border-line px-5 py-4">
          <span
            className={cn(
              "mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl",
              classChipClass(cls)
            )}
          >
            <CalendarDays className="h-4 w-4" />
          </span>
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-base font-semibold tracking-tight">
              {detail?.subject ?? meeting.subject ?? "Untitled meeting"}
            </h2>
            <div className="mt-0.5 flex items-center gap-2 text-xs text-neutral-400">
              {cls ? (
                <span className="inline-flex items-center gap-1.5">
                  <span className={cn("h-2 w-2 rounded-full", classDotClass(cls))} />
                  {CLASS_LABEL[cls] ?? cls}
                </span>
              ) : null}
              <span className="text-neutral-300">·</span>
              <span>{meeting.ownerName}</span>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-neutral-400 transition-colors hover:bg-neutral-100 hover:text-ink"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {loading ? (
            <div className="flex items-center justify-center gap-2 py-10 text-sm text-neutral-400">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading meeting…
            </div>
          ) : error ? (
            <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
              {error}
            </p>
          ) : detail ? (
            <div className="space-y-4">
              <div className="flex items-center gap-2 text-sm text-neutral-600">
                <Clock className="h-4 w-4 shrink-0 text-neutral-400" />
                {fmtTime(detail.startsAt)}
              </div>

              {detail.attendees && detail.attendees.length > 0 ? (
                <div>
                  <div className="mb-1.5 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-neutral-400">
                    <Users className="h-3.5 w-3.5" /> Attendees ({detail.attendees.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {detail.attendees.map((a, i) => (
                      <span
                        key={`${a}-${i}`}
                        className="rounded-full bg-neutral-100 px-2.5 py-0.5 text-xs text-neutral-600"
                      >
                        {a}
                      </span>
                    ))}
                  </div>
                </div>
              ) : null}

              <div>
                <div className="mb-1.5 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-neutral-400">
                  <FileText className="h-3.5 w-3.5" /> Summary
                </div>
                {detail.summary ? (
                  <p className="whitespace-pre-wrap text-sm leading-relaxed text-neutral-700">
                    {detail.summary}
                  </p>
                ) : (
                  <p className="text-sm italic text-neutral-400">
                    No summary available for this meeting.
                  </p>
                )}
              </div>

              {detail.proposalCount > 0 ? (
                <div className="flex items-center gap-2 rounded-xl border border-brand-100 bg-brand-50 px-3 py-2 text-xs text-brand-700">
                  <ListChecks className="h-4 w-4 shrink-0" />
                  {detail.proposalCount} AI proposal{detail.proposalCount === 1 ? "" : "s"} from
                  this meeting — review in the AI Assistant.
                </div>
              ) : null}
            </div>
          ) : null}
        </div>

        {detail?.transcriptId ? (
          <div className="border-t border-line px-5 py-3">
            <a
              href={`/assistant?transcript=${detail.transcriptId}`}
              className="btn-ghost w-full"
            >
              <FileText className="h-4 w-4" /> View transcript &amp; proposals
            </a>
          </div>
        ) : null}
      </div>
    </div>
  );
}
