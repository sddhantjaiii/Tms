"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Moon, Sun } from "lucide-react";
import type { ApiMoodPoint, ApiStandup } from "@/lib/types";

// ---------------------------------------------------------------------------
// MoodPicker — a small 1-5 mood selector. Controlled by the parent so the
// chosen value can travel with the standup upsert. Clicking the already-
// selected face clears it back to "no mood".
// ---------------------------------------------------------------------------
const MOODS: { value: number; emoji: string; label: string }[] = [
  { value: 1, emoji: "😞", label: "Rough" },
  { value: 2, emoji: "🙁", label: "Low" },
  { value: 3, emoji: "😐", label: "Okay" },
  { value: 4, emoji: "🙂", label: "Good" },
  { value: 5, emoji: "😄", label: "Great" },
];

export function MoodPicker({
  value,
  onChange,
  disabled,
}: {
  value: number | null;
  onChange: (v: number | null) => void;
  disabled?: boolean;
}) {
  return (
    <div className="flex items-center gap-1.5" role="group" aria-label="Mood">
      <span className="text-[11px] font-medium text-neutral-400">Mood</span>
      <div className="flex items-center gap-0.5">
        {MOODS.map((m) => {
          const active = value === m.value;
          return (
            <button
              key={m.value}
              type="button"
              disabled={disabled}
              aria-label={m.label}
              aria-pressed={active}
              title={m.label}
              onClick={() => onChange(active ? null : m.value)}
              className={
                "flex h-7 w-7 items-center justify-center rounded-md text-base leading-none transition " +
                (active
                  ? "bg-brand-50 ring-2 ring-brand-200"
                  : "opacity-50 hover:opacity-100 hover:bg-neutral-100") +
                (disabled ? " cursor-not-allowed opacity-30 hover:opacity-30" : "")
              }
            >
              {m.emoji}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** Emoji for a numeric (possibly fractional) mood average — used by trends. */
export function moodEmoji(avg: number): string {
  const i = Math.max(1, Math.min(5, Math.round(avg)));
  return MOODS[i - 1].emoji;
}

// ---------------------------------------------------------------------------
// StandupForm — the standup capture form, now carrying a mood. It PUTs the
// full standup (text + mood) to /api/standups via the same-origin proxy so the
// session cookie rides along, then refreshes the server-rendered list. The
// backend upsert clamps mood to 1-5 and treats this as a full upsert.
// ---------------------------------------------------------------------------
export function StandupForm({
  userId,
  date,
  kind,
  existing,
  editable,
}: {
  userId: string;
  date: string;
  kind: "morning" | "evening";
  existing?: ApiStandup;
  editable: boolean;
}) {
  const router = useRouter();
  const [mood, setMood] = useState<number | null>(null);
  const [busy, start] = useTransition();
  const labels =
    kind === "morning"
      ? { a: "Since last standup", b: "Today's plan" }
      : { a: "Done today", b: "Tomorrow's plan" };

  function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!editable) return;
    const fd = new FormData(e.currentTarget);
    const clean = (v: FormDataEntryValue | null) => {
      const x = String(v ?? "").trim();
      return x.length ? x : null;
    };
    start(async () => {
      await fetch("/api/standups", {
        method: "PUT",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          userId,
          date,
          kind,
          yesterday: clean(fd.get("yesterday")),
          today: clean(fd.get("today")),
          blockers: clean(fd.get("blockers")),
          mood,
        }),
      });
      router.refresh();
    });
  }

  return (
    <form onSubmit={onSubmit} className="flex h-full flex-col gap-2">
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
        <div className="flex items-center justify-between gap-2">
          <MoodPicker value={mood} onChange={setMood} disabled={busy} />
          <button className="btn-ghost px-3 py-1 text-xs" disabled={busy}>
            {busy ? "Saving…" : existing ? "Update" : "Save"}
          </button>
        </div>
      ) : null}
    </form>
  );
}

// ---------------------------------------------------------------------------
// TeamMoodTrend — manager-only mini trend. Fetches /api/mood (per-day averages,
// never per-person) for a recent window and draws a tiny sparkline of emoji.
// ---------------------------------------------------------------------------
function isoDaysAgo(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

export function TeamMoodTrend({ days = 14 }: { days?: number }) {
  const [points, setPoints] = useState<ApiMoodPoint[] | null>(null);
  const [loaded, setLoaded] = useState(false);

  if (!loaded) {
    setLoaded(true);
    fetch(`/api/mood?from=${isoDaysAgo(days)}&to=${isoDaysAgo(0)}`)
      .then((r) => (r.ok ? r.json() : []))
      .then((j: ApiMoodPoint[]) => setPoints(Array.isArray(j) ? j : []))
      .catch(() => setPoints([]));
  }

  if (!points || points.length === 0) {
    return (
      <span className="text-[11px] text-neutral-400">
        {points ? "No team mood yet" : "Loading team mood…"}
      </span>
    );
  }

  const avg = points.reduce((a, p) => a + p.avgMood, 0) / points.length;
  return (
    <div className="flex items-center gap-2 rounded-lg border border-line bg-white px-2.5 py-1.5">
      <span className="text-[11px] font-medium text-neutral-400">Team mood</span>
      <span className="flex items-center gap-0.5">
        {points.slice(-10).map((p) => (
          <span key={p.date} title={`${p.date}: ${p.avgMood.toFixed(1)} (${p.count})`} className="text-sm leading-none">
            {moodEmoji(p.avgMood)}
          </span>
        ))}
      </span>
      <span className="text-[11px] font-semibold tabular-nums text-neutral-500">avg {avg.toFixed(1)}</span>
    </div>
  );
}
