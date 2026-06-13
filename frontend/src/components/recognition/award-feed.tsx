import { Lock } from "lucide-react";
import { dateLabel } from "@/lib/utils";
import { Avatar, EmptyState } from "@/components/ui";
import { ValueIcon } from "@/components/value-icon";
import type { ApiAward } from "@/lib/types";

export function AwardFeed({ awards }: { awards: ApiAward[] }) {
  const feed = awards
    .filter((a) => a.status === "issued")
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt));

  if (feed.length === 0) {
    return <EmptyState title="No recognition yet" hint="Be the first to call out great work" />;
  }

  return (
    <ul className="space-y-2.5">
      {feed.map((a) => (
        <li key={a.id} className="rounded-xl border border-line/70 p-3.5">
          <div className="flex items-start gap-3">
            <Avatar name={a.toUserName} size="sm" />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-sm">
                <span className="font-medium">{a.fromUserName}</span>
                <span className="text-neutral-400">recognized</span>
                <span className="font-medium">{a.toUserName}</span>
                <span className={`bdg ${a.valueColorClass}`}>
                  <ValueIcon icon={a.valueIcon} /> {a.valueLabel}
                </span>
                {a.visibility === "private" ? (
                  <span className="inline-flex items-center gap-1 text-[11px] text-neutral-400">
                    <Lock className="h-3 w-3" /> private
                  </span>
                ) : null}
                {a.source !== "manual" ? (
                  <span className="rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-medium text-brand-600">
                    {a.source === "ai" ? "AI-spotted" : "via copilot"}
                  </span>
                ) : null}
              </div>
              {a.note ? <p className="mt-1 text-sm text-neutral-600">{a.note}</p> : null}
              <div className="mt-1 text-[11px] text-neutral-400">
                {dateLabel((a.issuedAt ?? a.createdAt).slice(0, 10))}
              </div>
            </div>
          </div>
        </li>
      ))}
    </ul>
  );
}
