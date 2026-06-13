"use client";

import { Trash2 } from "lucide-react";
import { deleteTask } from "@/app/actions";

// Client-only so the destructive submit can confirm first. Kept out of
// task-table.tsx so that file stays a Server Component (its parents pass a
// non-serializable managesOwner function prop, which can't cross to a client component).
export function DeleteTaskButton({ taskId }: { taskId: string }) {
  return (
    <form
      action={deleteTask}
      onSubmit={(e) => {
        if (!confirm("Delete this task? This removes its updates and notes.")) e.preventDefault();
      }}
      className="border-t border-line/40 px-3 py-1.5 text-right"
    >
      <input type="hidden" name="taskId" value={taskId} />
      <button className="inline-flex items-center gap-1 text-[11px] text-neutral-400 hover:text-rose-500">
        <Trash2 className="h-3 w-3" /> delete
      </button>
    </form>
  );
}
