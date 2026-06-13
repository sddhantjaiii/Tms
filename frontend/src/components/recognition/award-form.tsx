import { Award } from "lucide-react";
import { createAward } from "@/app/recognition-actions";
import { EmptyState } from "@/components/ui";
import { ValueIcon } from "@/components/value-icon";
import type { ApiUser, ApiValue } from "@/lib/types";

export function AwardForm({
  members,
  values,
  meId,
}: {
  members: ApiUser[];
  values: ApiValue[];
  meId: string;
}) {
  const recipients = members.filter((m) => m.id !== meId);
  const active = values.filter((v) => v.active);
  const defaultValueId = active[0]?.id ?? "";

  if (recipients.length === 0 || active.length === 0) {
    return (
      <EmptyState
        title="Nothing to recognize yet"
        hint={
          recipients.length === 0
            ? "No teammates available to award"
            : "An admin needs to add company values first"
        }
      />
    );
  }

  return (
    <form action={createAward} className="space-y-4">
      <div>
        <label className="label">Recognize</label>
        <select name="toUserId" required className="input" defaultValue="">
          <option value="" disabled>
            Choose a teammate…
          </option>
          {recipients.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name} · {m.roleTitle}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="label">For living a value</label>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {active.map((v, i) => (
            <label
              key={v.id}
              className="flex cursor-pointer items-center gap-2.5 rounded-xl border border-line/80 px-3 py-2.5 transition-colors hover:border-brand-500/40 has-[:checked]:border-brand-500 has-[:checked]:bg-brand-50/50"
            >
              <input
                type="radio"
                name="valueId"
                value={v.id}
                defaultChecked={v.id === defaultValueId && i === 0}
                className="h-3.5 w-3.5"
                required
              />
              <span className={`bdg ${v.colorClass}`}>
                <ValueIcon icon={v.icon} /> {v.label}
              </span>
              {v.tier === "leadership" ? (
                <span className="ml-auto text-[10px] font-medium uppercase tracking-wide text-neutral-400">
                  needs approval
                </span>
              ) : null}
            </label>
          ))}
        </div>
      </div>

      <div>
        <label className="label">Note</label>
        <textarea
          name="note"
          rows={3}
          placeholder="What did they do? Be specific — great recognition is concrete."
          className="input text-sm"
        />
      </div>

      <div className="flex flex-wrap items-end justify-between gap-3">
        <fieldset className="flex items-center gap-4">
          <legend className="label mb-1.5">Visibility</legend>
          <label className="flex items-center gap-1.5 text-sm text-neutral-600">
            <input type="radio" name="visibility" value="public" defaultChecked className="h-3.5 w-3.5" />
            Public
          </label>
          <label className="flex items-center gap-1.5 text-sm text-neutral-600">
            <input type="radio" name="visibility" value="private" className="h-3.5 w-3.5" />
            Private
          </label>
        </fieldset>
        <button className="btn-primary">
          <Award className="h-4 w-4" /> Give recognition
        </button>
      </div>
    </form>
  );
}
