import { Plus } from "lucide-react";
import { createGoal } from "@/app/goals-actions";

export function GoalForm() {
  return (
    <form action={createGoal} className="space-y-3">
      <div>
        <label className="label">Goal</label>
        <input
          name="title"
          required
          placeholder="What do you want to achieve this quarter?"
          className="input"
        />
      </div>

      <div>
        <label className="label">Details</label>
        <textarea
          name="description"
          rows={2}
          placeholder="Why it matters and how you'll measure it (optional)"
          className="input text-sm"
        />
      </div>

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <label className="label">Target date</label>
          <input type="date" name="targetDate" className="input" />
        </div>
        <button className="btn-primary">
          <Plus className="h-4 w-4" /> Add goal
        </button>
      </div>
    </form>
  );
}
