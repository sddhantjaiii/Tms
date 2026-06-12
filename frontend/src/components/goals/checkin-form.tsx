import { CheckCircle2 } from "lucide-react";
import { checkinGoal } from "@/app/goals-actions";
import type { ApiGoal } from "@/lib/types";

export function CheckinForm({ goal }: { goal: ApiGoal }) {
  return (
    <form action={checkinGoal} className="flex flex-wrap items-end gap-2">
      <input type="hidden" name="id" value={goal.id} />
      <div className="w-20">
        <label className="label">Progress</label>
        <div className="flex items-center">
          <input
            type="number"
            name="progressPct"
            min={0}
            max={100}
            required
            defaultValue={goal.latestProgress ?? 0}
            className="input text-sm tabular-nums"
          />
          <span className="ml-1 text-xs text-neutral-400">%</span>
        </div>
      </div>
      <div className="min-w-[10rem] flex-1">
        <label className="label">Note</label>
        <input
          name="note"
          placeholder="What moved the needle? (optional)"
          className="input text-sm"
        />
      </div>
      <button className="btn-ghost px-3 py-1.5 text-xs">
        <CheckCircle2 className="h-3.5 w-3.5" /> Check in
      </button>
    </form>
  );
}
