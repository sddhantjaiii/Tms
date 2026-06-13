import { ChevronDown, Plus, Save } from "lucide-react";
import { createTask, updateManagerComment, updateTask } from "@/app/actions";
import type { ApiTask, ApiUser } from "@/lib/types";
import { TASK_STATUSES } from "@/lib/types";
import { StatusBadge, EmptyState } from "@/components/ui";
import { SubmitButton } from "@/components/submit-button";
import { DeleteTaskButton } from "@/components/delete-task-button";

type TaskWithUser = ApiTask & { user?: ApiUser };

export function TaskList({
  tasks,
  viewerId,
  managesOwner,
  showOwner = false,
}: {
  tasks: TaskWithUser[];
  viewerId: string;
  managesOwner: (userId: string) => boolean;
  showOwner?: boolean;
}) {
  if (!tasks.length) {
    return <EmptyState title="No tasks for this month" hint="Add one below or import from a standup transcript" />;
  }
  return (
    <ul className="space-y-2">
      {tasks.map((t) => {
        const canEdit = t.userId === viewerId || managesOwner(t.userId);
        const isManager = managesOwner(t.userId);
        return (
          <li key={t.id} className="rounded-xl border border-line/80 bg-white">
            <form action={updateTask}>
              <input type="hidden" name="taskId" value={t.id} />
              <div className="flex flex-wrap items-center gap-2 px-3 py-2.5">
                {showOwner && t.user ? (
                  <span className="w-24 shrink-0 truncate text-xs font-medium text-neutral-500">
                    {t.user.name.split(" ")[0]}
                  </span>
                ) : null}
                <input
                  name="title"
                  defaultValue={t.title}
                  disabled={!canEdit}
                  className="input-bare min-w-0 flex-1 font-medium"
                />
                {canEdit ? (
                  <select name="status" defaultValue={t.status} className="input w-36 py-1.5">
                    {TASK_STATUSES.map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                ) : (
                  <StatusBadge status={t.status} />
                )}
                <div className="flex items-center gap-1">
                  <input
                    name="percentComplete"
                    type="number"
                    min={0}
                    max={100}
                    defaultValue={t.percentComplete}
                    disabled={!canEdit}
                    className="input w-16 py-1.5 text-right tabular-nums"
                  />
                  <span className="text-xs text-neutral-500">%</span>
                </div>
                <div className="flex items-center gap-1" title="Estimated hours">
                  <input
                    name="estimateHours"
                    type="number"
                    min={0}
                    step={0.5}
                    defaultValue={t.estimateHours ?? ""}
                    disabled={!canEdit}
                    placeholder="est"
                    className="input w-14 py-1.5 text-right tabular-nums"
                  />
                  <span className="text-[11px] text-neutral-500">/</span>
                  <input
                    name="actualHours"
                    type="number"
                    min={0}
                    step={0.5}
                    defaultValue={t.actualHours ?? ""}
                    disabled={!canEdit}
                    placeholder="act"
                    title="Actual hours"
                    className="input w-14 py-1.5 text-right tabular-nums"
                  />
                  <span className="text-xs text-neutral-500">h</span>
                </div>
                {t.hoursVariance != null ? (
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-medium tabular-nums ${
                      t.hoursVariance > 0 ? "bg-rose-50 text-rose-600" : "bg-emerald-50 text-emerald-600"
                    }`}
                    title="Actual minus estimate"
                  >
                    {t.hoursVariance > 0 ? `+${t.hoursVariance}h over` : `${t.hoursVariance}h`}
                  </span>
                ) : null}
                {canEdit ? (
                  <SubmitButton className="btn-ghost px-2.5 py-1.5" pendingText="Saving…">
                    <Save className="h-3.5 w-3.5" aria-label="Save" />
                    <span className="sr-only">Save</span>
                  </SubmitButton>
                ) : null}
              </div>

              <details className="group border-t border-line/60">
                <summary className="flex cursor-pointer items-center gap-1 px-3 py-1.5 text-[11px] font-medium text-neutral-500 hover:text-neutral-600">
                  <ChevronDown className="h-3 w-3 transition-transform group-open:rotate-180" />
                  Updates, dates & comments
                  {t.blockers ? <span className="ml-2 rounded bg-rose-50 px-1.5 text-[10px] text-rose-600">blocker</span> : null}
                  {t.managerComments ? (
                    <span className="ml-1 rounded bg-brand-50 px-1.5 text-[10px] text-brand-600">manager note</span>
                  ) : null}
                </summary>
                <div className="grid gap-3 px-3 pb-3 pt-1 sm:grid-cols-2">
                  <div>
                    <label className="label">Weekly update</label>
                    <textarea
                      name="weeklyUpdate"
                      rows={2}
                      defaultValue={t.weeklyUpdate ?? ""}
                      disabled={!canEdit}
                      className="input text-xs"
                      placeholder="What moved this week?"
                    />
                  </div>
                  <div>
                    <label className="label">Blockers</label>
                    <textarea
                      name="blockers"
                      rows={2}
                      defaultValue={t.blockers ?? ""}
                      disabled={!canEdit}
                      className="input text-xs"
                      placeholder="Anything in the way?"
                    />
                  </div>
                  <div className="flex gap-2">
                    <div className="flex-1">
                      <label className="label">Start</label>
                      <input type="date" name="startDate" defaultValue={t.startDate ?? ""} disabled={!canEdit} className="input py-1.5 text-xs" />
                    </div>
                    <div className="flex-1">
                      <label className="label">End</label>
                      <input type="date" name="endDate" defaultValue={t.endDate ?? ""} disabled={!canEdit} className="input py-1.5 text-xs" />
                    </div>
                  </div>
                  <div className="flex items-end justify-end gap-2">
                    {canEdit ? (
                      <SubmitButton className="btn-primary px-3 py-1.5 text-xs" pendingText="Saving…">
                        Save changes
                      </SubmitButton>
                    ) : null}
                  </div>
                </div>
              </details>
            </form>

            {isManager ? (
              <form action={updateManagerComment} className="flex items-end gap-2 border-t border-line/60 bg-brand-50/40 px-3 py-2">
                <input type="hidden" name="taskId" value={t.id} />
                <div className="flex-1">
                  <label className="label text-brand-600">Manager comment</label>
                  <input
                    name="managerComments"
                    defaultValue={t.managerComments ?? ""}
                    className="input py-1.5 text-xs"
                    placeholder="Visible to the member"
                  />
                </div>
                <SubmitButton className="btn-ghost px-3 py-1.5 text-xs" pendingText="Saving…">
                  Save
                </SubmitButton>
              </form>
            ) : t.managerComments ? (
              <p className="border-t border-line/60 bg-brand-50/40 px-3 py-2 text-xs text-neutral-600">
                <span className="font-medium text-brand-700">Manager:</span> {t.managerComments}
              </p>
            ) : null}

            {(t.userId === viewerId || isManager) && <DeleteTaskButton taskId={t.id} />}
          </li>
        );
      })}
    </ul>
  );
}

export function AddTaskForm({
  userId,
  month,
  users,
}: {
  userId?: string;
  month: string;
  users?: ApiUser[]; // when provided, show owner picker (manager view)
}) {
  return (
    <form action={createTask} className="mt-3 flex flex-wrap items-center gap-2 rounded-xl border border-dashed border-line px-3 py-2.5">
      <Plus className="h-4 w-4 text-neutral-300" />
      <input type="hidden" name="month" value={month} />
      {users ? (
        <select name="userId" className="input w-40 py-1.5 text-xs" defaultValue={userId}>
          {users.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name}
            </option>
          ))}
        </select>
      ) : (
        <input type="hidden" name="userId" value={userId} />
      )}
      <input name="title" required placeholder="Add a task / deliverable…" className="input min-w-0 flex-1 py-1.5 text-sm" />
      <SubmitButton className="btn-primary px-3 py-1.5 text-xs" pendingText="Saving…">
        Add task
      </SubmitButton>
    </form>
  );
}
