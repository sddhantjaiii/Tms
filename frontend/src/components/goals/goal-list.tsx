import { Target } from "lucide-react";
import { updateGoal } from "@/app/goals-actions";
import { dateLabel } from "@/lib/utils";
import { EmptyState, ProgressBar, StatusBadge } from "@/components/ui";
import { CheckinForm } from "@/components/goals/checkin-form";
import type { ApiGoal } from "@/lib/types";

const STATUS_LABEL: Record<string, string> = {
  active: "Active",
  done: "Done",
  dropped: "Dropped",
};

function StatusControl({ goal }: { goal: ApiGoal }) {
  // Owner-only inline status change. Submits on selecting a new value.
  return (
    <form action={updateGoal}>
      <input type="hidden" name="id" value={goal.id} />
      <select
        name="status"
        defaultValue={goal.status}
        className="input-bare text-xs text-neutral-500"
      >
        <option value="active">Active</option>
        <option value="done">Done</option>
        <option value="dropped">Dropped</option>
      </select>
      <button className="ml-1 text-[11px] font-medium text-brand-600 hover:underline">
        update
      </button>
    </form>
  );
}

function GoalCard({
  goal,
  canCheckin,
  isOwner,
}: {
  goal: ApiGoal;
  canCheckin: boolean;
  isOwner: boolean;
}) {
  const progress = goal.latestProgress ?? 0;
  const recent = goal.checkins.slice(0, 3);
  return (
    <div className="rounded-xl border border-line/70 p-4">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand-600">
          <Target className="h-4 w-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">{goal.title}</span>
            <StatusBadge status={STATUS_LABEL[goal.status] ?? goal.status} />
          </div>
          {goal.description ? (
            <p className="mt-1 text-sm text-neutral-600">{goal.description}</p>
          ) : null}
          <div className="mt-1 text-[11px] text-neutral-400">
            {goal.targetDate ? <>Target {dateLabel(goal.targetDate)}</> : "No target date"}
          </div>
        </div>
        {isOwner ? <StatusControl goal={goal} /> : null}
      </div>

      <div className="mt-3">
        <ProgressBar value={progress} />
      </div>

      {recent.length ? (
        <ul className="mt-3 space-y-1.5 border-t border-line/60 pt-3">
          {recent.map((c) => (
            <li key={c.id} className="flex items-start gap-2 text-xs text-neutral-500">
              <span className="tabular-nums font-medium text-neutral-600">{c.progressPct}%</span>
              <span className="min-w-0 flex-1">
                {c.note ?? <span className="text-neutral-400">no note</span>}
              </span>
              <span className="shrink-0 text-neutral-400">{dateLabel(c.createdAt.slice(0, 10))}</span>
            </li>
          ))}
        </ul>
      ) : null}

      {canCheckin ? (
        <div className="mt-3 border-t border-line/60 pt-3">
          <CheckinForm goal={goal} />
        </div>
      ) : null}
    </div>
  );
}

export function GoalList({
  goals,
  canCheckin,
  isOwner,
  emptyHint,
}: {
  goals: ApiGoal[];
  canCheckin: boolean;
  isOwner: boolean;
  emptyHint?: string;
}) {
  if (goals.length === 0) {
    return <EmptyState title="No goals yet" hint={emptyHint} />;
  }
  return (
    <div className="space-y-3">
      {goals.map((g) => (
        <GoalCard key={g.id} goal={g} canCheckin={canCheckin} isOwner={isOwner} />
      ))}
    </div>
  );
}
