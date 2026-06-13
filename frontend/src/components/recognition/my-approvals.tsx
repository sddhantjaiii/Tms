import { dateLabel } from "@/lib/utils";
import { decideAward } from "@/app/recognition-actions";
import { Avatar, EmptyState } from "@/components/ui";
import { ValueIcon } from "@/components/value-icon";
import type { ApiAward } from "@/lib/types";

export function MyApprovals({ pending }: { pending: ApiAward[] }) {
  if (pending.length === 0) {
    return <EmptyState title="Nothing awaiting your approval" hint="Badges that need your sign-off land here" />;
  }

  return (
    <ul className="space-y-2.5">
      {pending.map((a) => (
        <li key={a.id} className="rounded-xl border border-amber-200 bg-amber-50/40 p-3.5">
          <div className="flex items-start gap-3">
            <Avatar name={a.toUserName} size="sm" />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-sm">
                <span className="font-medium">{a.fromUserName}</span>
                <span className="text-neutral-400">wants to recognize</span>
                <span className="font-medium">{a.toUserName}</span>
                <span className={`bdg ${a.valueColorClass}`}>
                  <ValueIcon icon={a.valueIcon} /> {a.valueLabel}
                </span>
              </div>
              {a.note ? <p className="mt-1 text-sm text-neutral-600">{a.note}</p> : null}
              <div className="mt-1 text-[11px] text-neutral-400">{dateLabel(a.createdAt.slice(0, 10))}</div>
            </div>
            <div className="flex shrink-0 gap-1.5">
              <form action={decideAward}>
                <input type="hidden" name="id" value={a.id} />
                <input type="hidden" name="approve" value="true" />
                <button className="btn-success px-3 py-1.5 text-xs">Approve</button>
              </form>
              <form action={decideAward}>
                <input type="hidden" name="id" value={a.id} />
                <input type="hidden" name="approve" value="false" />
                <button className="btn-danger px-3 py-1.5 text-xs">Reject</button>
              </form>
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
}
