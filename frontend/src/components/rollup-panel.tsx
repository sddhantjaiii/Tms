"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Loader2, Sparkles, Pencil } from "lucide-react";
import { generateRollup, approveRollup } from "@/app/insights-actions";
import { EmptyState } from "@/components/ui";
import type { ApiRollup } from "@/lib/types";

/** Minimal markdown → React renderer: headings, bullets, **bold**. No new deps. */
function renderInline(text: string, keyBase: string) {
  // Split on **bold** spans, keeping the delimiters' content.
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    const m = part.match(/^\*\*([^*]+)\*\*$/);
    if (m) {
      return (
        <strong key={`${keyBase}-${i}`} className="font-semibold text-ink">
          {m[1]}
        </strong>
      );
    }
    return <span key={`${keyBase}-${i}`}>{part}</span>;
  });
}

function Markdown({ md }: { md: string }) {
  const lines = md.replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let bullets: string[] = [];

  const flushBullets = () => {
    if (bullets.length === 0) return;
    const items = bullets;
    blocks.push(
      <ul key={`ul-${blocks.length}`} className="my-2 list-disc space-y-1 pl-5 text-sm text-neutral-700">
        {items.map((b, i) => (
          <li key={i}>{renderInline(b, `b-${blocks.length}-${i}`)}</li>
        ))}
      </ul>
    );
    bullets = [];
  };

  lines.forEach((raw, idx) => {
    const line = raw.trimEnd();
    const heading = line.match(/^(#{1,3})\s+(.*)$/);
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);

    if (heading) {
      flushBullets();
      const level = heading[1].length;
      const cls =
        level === 1
          ? "mt-3 mb-1.5 text-base font-semibold text-ink first:mt-0"
          : "mt-3 mb-1 text-sm font-semibold text-ink first:mt-0";
      blocks.push(
        <p key={`h-${idx}`} className={cls}>
          {renderInline(heading[2], `h-${idx}`)}
        </p>
      );
    } else if (bullet) {
      bullets.push(bullet[1]);
    } else if (line.trim() === "") {
      flushBullets();
    } else {
      flushBullets();
      blocks.push(
        <p key={`p-${idx}`} className="my-1.5 text-sm leading-relaxed text-neutral-700">
          {renderInline(line, `p-${idx}`)}
        </p>
      );
    }
  });
  flushBullets();

  return <div>{blocks}</div>;
}

function StatusTag({ status }: { status: string }) {
  const approved = status === "approved";
  return (
    <span
      className={`badge ${
        approved
          ? "border border-emerald-200 bg-emerald-50 text-emerald-700"
          : "border border-amber-200 bg-amber-50 text-amber-700"
      }`}
    >
      {approved ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Pencil className="h-3.5 w-3.5" />}
      {approved ? "Approved" : "Draft"}
    </span>
  );
}

function RollupCard({ rollup }: { rollup: ApiRollup }) {
  const router = useRouter();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(rollup.summaryMd);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const isDraft = rollup.status !== "approved";
  const citations = rollup.sourceStandupIds ?? [];

  const onApprove = () =>
    start(async () => {
      setError(null);
      try {
        const fd = new FormData();
        fd.set("id", rollup.id);
        fd.set("summaryMd", draft);
        await approveRollup(fd);
        setEditing(false);
        router.refresh();
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to approve");
      }
    });

  return (
    <div className="rounded-xl border border-line">
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-neutral-50/70 px-4 py-2.5">
        <StatusTag status={rollup.status} />
        <span className="text-xs capitalize text-neutral-500">{rollup.kind} rollup</span>
        {citations.length ? (
          <span className="text-xs text-neutral-400">
            · {citations.length} standup{citations.length === 1 ? "" : "s"} cited
          </span>
        ) : null}
        {rollup.approvedAt ? (
          <span className="ml-auto text-[11px] text-neutral-400">
            approved {new Date(rollup.approvedAt).toLocaleString()}
          </span>
        ) : null}
      </div>

      <div className="p-4">
        {editing ? (
          <textarea
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            rows={Math.max(8, draft.split("\n").length + 1)}
            className="input font-mono text-xs leading-relaxed"
          />
        ) : (
          <Markdown md={rollup.summaryMd} />
        )}

        {error ? (
          <p className="mt-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{error}</p>
        ) : null}

        {isDraft ? (
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {editing ? (
              <>
                <button className="btn-success" disabled={pending} onClick={onApprove}>
                  {pending ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" /> Approving…
                    </>
                  ) : (
                    <>
                      <CheckCircle2 className="h-4 w-4" /> Approve
                    </>
                  )}
                </button>
                <button
                  className="btn-ghost"
                  disabled={pending}
                  onClick={() => {
                    setDraft(rollup.summaryMd);
                    setEditing(false);
                    setError(null);
                  }}
                >
                  Cancel
                </button>
              </>
            ) : (
              <>
                <button className="btn-success" disabled={pending} onClick={onApprove}>
                  <CheckCircle2 className="h-4 w-4" /> Approve
                </button>
                <button className="btn-ghost" onClick={() => setEditing(true)}>
                  <Pencil className="h-4 w-4" /> Edit
                </button>
              </>
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}

export function RollupPanel({ date, rollups }: { date: string; rollups: ApiRollup[] }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [generating, start] = useTransition();

  const onGenerate = () =>
    start(async () => {
      setError(null);
      try {
        const fd = new FormData();
        fd.set("date", date);
        fd.set("kind", "evening");
        await generateRollup(fd);
        router.refresh();
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to generate rollup");
      }
    });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <label className="label mb-0">Date</label>
        <input
          type="date"
          value={date}
          onChange={(e) => {
            if (e.target.value) router.push(`/rollups?date=${e.target.value}`);
          }}
          className="input w-44"
        />
        <button className="btn-primary ml-auto" disabled={generating} onClick={onGenerate}>
          {generating ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Generating…
            </>
          ) : (
            <>
              <Sparkles className="h-4 w-4" /> Generate today&apos;s rollup
            </>
          )}
        </button>
      </div>

      {error ? (
        <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{error}</p>
      ) : null}

      {rollups.length === 0 ? (
        <EmptyState
          title="No rollup for this date yet"
          hint="Generate one from your team's standups — you'll review the draft before it's approved."
        />
      ) : (
        <div className="space-y-3">
          {rollups.map((r) => (
            <RollupCard key={r.id} rollup={r} />
          ))}
        </div>
      )}
    </div>
  );
}
