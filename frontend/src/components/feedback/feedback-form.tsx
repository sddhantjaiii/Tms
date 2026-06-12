"use client";

import { useMemo, useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { submitFeedback } from "@/app/feedback-actions";
import { cn } from "@/lib/utils";
import type { ApiUser, ApiProject, ApiValue } from "@/lib/types";

const TYPES = [
  { key: "top_down", label: "Top-down" },
  { key: "peer", label: "Peer" },
  { key: "kudos", label: "Kudos" },
  { key: "upward", label: "Upward" },
] as const;

type FeedbackType = (typeof TYPES)[number]["key"];

export function FeedbackForm({
  members,
  projects,
  values,
}: {
  members: ApiUser[];
  projects: ApiProject[];
  values: ApiValue[];
}) {
  const router = useRouter();
  const formRef = useRef<HTMLFormElement>(null);
  const [type, setType] = useState<FeedbackType>("top_down");
  const [ratings, setRatings] = useState<Record<string, number>>({});
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);
  const [saving, startSaving] = useTransition();

  const anonymousAllowed = type === "peer" || type === "upward";
  const ratingsJson = useMemo(() => JSON.stringify(ratings), [ratings]);

  return (
    <form
      ref={formRef}
      action={(fd) =>
        startSaving(async () => {
          fd.set("type", type);
          fd.set("ratings", ratingsJson);
          if (!anonymousAllowed) fd.delete("anonymous");
          try {
            await submitFeedback(fd);
            setError(null);
            setResult("Feedback sent.");
            setRatings({});
            formRef.current?.reset();
            router.refresh();
          } catch (e) {
            setResult(null);
            setError(e instanceof Error ? e.message : "Could not send feedback");
          }
        })
      }
      className="space-y-3"
    >
      <div className="flex flex-wrap gap-1.5">
        {TYPES.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setType(t.key)}
            className={cn(
              "badge border",
              type === t.key
                ? "border-brand-200 bg-brand-50 text-brand-700"
                : "border-line bg-white text-neutral-500"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="label">Recipient</label>
          <select name="toUserId" required defaultValue="" className="input">
            <option value="" disabled>
              Select a person…
            </option>
            {members.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name} · {m.roleTitle}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">Project (optional)</label>
          <select name="projectId" defaultValue="" className="input">
            <option value="">No project</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div>
        <label className="label">Rate against the values (1–5)</label>
        {values.length === 0 ? (
          <p className="text-xs text-neutral-400">No active values to rate.</p>
        ) : (
          <div className="space-y-1.5">
            {values.map((v) => (
              <div
                key={v.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-line/70 px-3 py-1.5"
              >
                <span className="flex items-center gap-1.5 text-sm text-neutral-700">
                  <span className={cn("bdg", v.colorClass)}>
                    <i className={cn("ti", v.icon)} />
                    {v.label}
                  </span>
                </span>
                <div className="flex gap-1">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button
                      key={n}
                      type="button"
                      onClick={() =>
                        setRatings((r) => ({ ...r, [v.key]: n }))
                      }
                      className={cn(
                        "h-7 w-7 rounded-md border text-xs font-semibold tabular-nums",
                        ratings[v.key] === n
                          ? "border-brand-300 bg-brand-500 text-white"
                          : "border-line bg-white text-neutral-500 hover:bg-neutral-50"
                      )}
                    >
                      {n}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div>
        <label className="label">Feedback</label>
        <textarea
          name="body"
          rows={3}
          placeholder="What did they do well, or what could be better?"
          className="input text-sm"
        />
      </div>

      <div className="flex items-center justify-between">
        {anonymousAllowed ? (
          <label className="flex items-center gap-1.5 text-xs text-neutral-500">
            <input type="checkbox" name="anonymous" className="h-3.5 w-3.5" />
            Submit anonymously
          </label>
        ) : (
          <span />
        )}
        <button className="btn-primary px-3 py-1.5 text-xs" disabled={saving}>
          {saving ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Sending…
            </>
          ) : (
            "Send feedback"
          )}
        </button>
      </div>

      {error ? (
        <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs leading-relaxed text-rose-700">{error}</p>
      ) : null}
      {result ? (
        <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs leading-relaxed text-emerald-700">{result}</p>
      ) : null}
    </form>
  );
}
