"use client";

import { useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { requestFeedback, updateRequest } from "@/app/feedback-actions";
import { dateLabel } from "@/lib/utils";
import { StatusBadge, EmptyState } from "@/components/ui";
import type { ApiUser, ApiFeedbackRequest } from "@/lib/types";

function RequestRow({ r }: { r: ApiFeedbackRequest }) {
  const router = useRouter();
  const [saving, startSaving] = useTransition();
  return (
    <li className="rounded-xl border border-line/70 p-3">
      <div className="mb-1 flex items-center gap-2 text-[11px] text-neutral-400">
        <span className="badge bg-neutral-100 text-neutral-600">{r.kind}</span>
        <span>{r.cycleLabel}</span>
        <StatusBadge status={r.status} />
        {r.dueDate ? <span className="ml-auto">due {dateLabel(r.dueDate)}</span> : null}
      </div>
      <div className="text-sm text-neutral-700">
        {r.requesterName} requested feedback
      </div>
      {r.status === "pending" ? (
        <form
          action={(fd) =>
            startSaving(async () => {
              await updateRequest(fd);
              router.refresh();
            })
          }
          className="mt-1.5"
        >
          <input type="hidden" name="id" value={r.id} />
          <input type="hidden" name="status" value="submitted" />
          <button className="btn-ghost px-3 py-1 text-xs" disabled={saving}>
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Mark submitted"}
          </button>
        </form>
      ) : null}
    </li>
  );
}

export function RequestList({
  incoming,
  members,
}: {
  incoming: ApiFeedbackRequest[];
  members: ApiUser[];
}) {
  const router = useRouter();
  const formRef = useRef<HTMLFormElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, startSaving] = useTransition();

  return (
    <div>
      <h3 className="section-title mb-3">Request cycles</h3>

      <form
        ref={formRef}
        action={(fd) =>
          startSaving(async () => {
            try {
              await requestFeedback(fd);
              setError(null);
              formRef.current?.reset();
              router.refresh();
            } catch (e) {
              setError(e instanceof Error ? e.message : "Could not request feedback");
            }
          })
        }
        className="mb-4 space-y-2"
      >
        <div>
          <label className="label">Ask</label>
          <select name="targetId" required defaultValue="" className="input text-sm">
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
        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="label">Kind</label>
            <select name="kind" defaultValue="peer" className="input text-sm">
              <option value="peer">peer</option>
              <option value="upward">upward</option>
            </select>
          </div>
          <div>
            <label className="label">Due (optional)</label>
            <input name="dueDate" type="date" className="input text-sm" />
          </div>
        </div>
        <div>
          <label className="label">Cycle label</label>
          <input name="cycleLabel" required placeholder="e.g. Q2 2026" className="input text-sm" />
        </div>
        <button className="btn-primary w-full px-3 py-1.5 text-xs" disabled={saving}>
          {saving ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Requesting…
            </>
          ) : (
            "Request feedback"
          )}
        </button>
        {error ? (
          <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs leading-relaxed text-rose-700">{error}</p>
        ) : null}
      </form>

      <h4 className="mb-2 text-xs font-medium uppercase tracking-wider text-neutral-400">Asked of you</h4>
      {incoming.length === 0 ? (
        <EmptyState title="No open requests" />
      ) : (
        <ul className="space-y-2">
          {incoming.map((r) => (
            <RequestRow key={r.id} r={r} />
          ))}
        </ul>
      )}
    </div>
  );
}
