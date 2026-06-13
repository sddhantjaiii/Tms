import { Trophy } from "lucide-react";
import { Avatar, EmptyState } from "@/components/ui";
import { ValueIcon } from "@/components/value-icon";
import type { ApiLeaderboardRow, ApiValue } from "@/lib/types";

export function Leaderboard({
  rows,
  values,
}: {
  rows: ApiLeaderboardRow[];
  values: ApiValue[];
}) {
  const byKey = new Map(values.map((v) => [v.key, v]));
  const ranked = [...rows].sort((a, b) => b.count - a.count);

  if (ranked.length === 0) {
    return <EmptyState title="No badges issued yet" hint="The leaderboard fills up as recognition flows" />;
  }

  const top = ranked[0]?.count ?? 0;

  return (
    <ol className="space-y-2">
      {ranked.map((row, i) => (
        <li key={row.userId} className="flex items-center gap-3 rounded-xl border border-line/70 px-3 py-2.5">
          <span
            className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
              i === 0
                ? "bg-amber-100 text-amber-700"
                : i === 1
                  ? "bg-neutral-200 text-neutral-600"
                  : i === 2
                    ? "bg-orange-100 text-orange-700"
                    : "bg-neutral-100 text-neutral-400"
            }`}
          >
            {i < 3 ? <Trophy className="h-3 w-3" /> : i + 1}
          </span>
          <Avatar name={row.userName} size="sm" />
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-medium">{row.userName}</div>
            <div className="mt-1 flex flex-wrap gap-1">
              {Object.entries(row.byValue)
                .filter(([, n]) => n > 0)
                .sort((a, b) => b[1] - a[1])
                .map(([key, n]) => {
                  const v = byKey.get(key);
                  if (!v) return null;
                  return (
                    <span key={key} className={`bdg ${v.colorClass}`}>
                      <ValueIcon icon={v.icon} /> {v.label} · {n}
                    </span>
                  );
                })}
            </div>
          </div>
          <span
            className="ml-auto shrink-0 text-lg font-semibold tabular-nums tracking-tight"
            title={`${row.count} badge${row.count === 1 ? "" : "s"}`}
          >
            {row.count}
          </span>
          <div className="hidden h-1.5 w-16 shrink-0 overflow-hidden rounded-full bg-neutral-100 sm:block">
            <div
              className="h-full rounded-full bg-brand-500"
              style={{ width: `${top ? (row.count / top) * 100 : 0}%` }}
            />
          </div>
        </li>
      ))}
    </ol>
  );
}
