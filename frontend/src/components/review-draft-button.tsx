"use client";

import { useRef, useState, useTransition } from "react";
import { Loader2, Sparkles } from "lucide-react";
import { draftReview } from "@/app/insights-actions";
import type { ApiReviewDraft } from "@/lib/types";

/**
 * Manager-only affordance inside the monthly-review form. Calls the AI
 * review-draft endpoint and pre-fills the remarks textarea + score input of
 * the enclosing form (uncontrolled defaultValue inputs — set via the DOM), then
 * surfaces the rationale + cited evidence so the manager can edit before saving.
 */
export function ReviewDraftButton({ userId, month }: { userId: string; month: string }) {
  const rootRef = useRef<HTMLDivElement>(null);
  const [draft, setDraft] = useState<ApiReviewDraft | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, start] = useTransition();

  function fillForm(d: ApiReviewDraft) {
    const form = rootRef.current?.closest("form");
    if (!form) return;
    const remarks = form.elements.namedItem("remarks");
    if (remarks instanceof HTMLInputElement || remarks instanceof HTMLTextAreaElement) {
      remarks.value = d.remarks;
    }
    const score = form.elements.namedItem("perfScore");
    if (score instanceof HTMLInputElement && d.suggestedScore != null) {
      score.value = String(d.suggestedScore);
    }
  }

  function onDraft() {
    setErr(null);
    start(async () => {
      try {
        const fd = new FormData();
        fd.set("userId", userId);
        fd.set("month", month);
        const d = await draftReview(fd);
        setDraft(d);
        fillForm(d);
      } catch (e) {
        setErr(e instanceof Error ? e.message : "Couldn't draft a review");
      }
    });
  }

  return (
    <div ref={rootRef} className="col-span-2 space-y-2 sm:col-span-4">
      <div className="flex items-center gap-2">
        <button type="button" className="btn-ghost" onClick={onDraft} disabled={busy}>
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4 text-brand-600" />}
          {busy ? "Drafting…" : "Draft with AI"}
        </button>
        <span className="text-[11px] text-neutral-400">
          Rolls up this month&apos;s feedback, your private notes &amp; tasks — review before saving.
        </span>
      </div>

      {err ? <p className="text-xs text-rose-600">{err}</p> : null}

      {draft ? (
        <div className="rounded-xl border border-brand-200 bg-brand-50/60 p-3 text-xs">
          <div className="mb-1.5 flex items-center gap-1.5 font-medium text-brand-700">
            <Sparkles className="h-3.5 w-3.5" />
            Draft applied — remarks{draft.suggestedScore != null ? " & score" : ""} filled above.
          </div>
          {draft.rationale ? <p className="leading-relaxed text-neutral-600">{draft.rationale}</p> : null}
          {draft.evidence.length > 0 ? (
            <div className="mt-2">
              <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-neutral-400">Based on</div>
              <ul className="flex flex-wrap gap-1.5">
                {draft.evidence.map((e) => (
                  <li
                    key={`${e.entity}:${e.entityId}`}
                    className="rounded-full bg-white px-2 py-0.5 text-[11px] text-neutral-600 ring-1 ring-line/70"
                  >
                    {e.label}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
