import Link from "next/link";
import type { ApiUser } from "@/lib/types";
import { Avatar } from "@/components/ui";
import { cn } from "@/lib/utils";

type Member = ApiUser & { manager?: ApiUser | null };

function Node({ user, childrenOf }: { user: Member; childrenOf: Map<string | null, Member[]> }) {
  const kids = childrenOf.get(user.id) ?? [];
  return (
    <li>
      <div className="flex justify-center">
        <Link
          href={`/team/${user.id}`}
          className={cn(
            "inline-flex items-center gap-2.5 rounded-xl border border-line bg-white px-3.5 py-2 shadow-card transition-shadow hover:shadow-pop",
            !user.active && "opacity-50"
          )}
        >
          <Avatar name={user.name} size="sm" />
          <span>
            <span className="block text-sm font-medium leading-tight">{user.name}</span>
            <span className="block text-[11px] text-neutral-400">{user.roleTitle}</span>
          </span>
        </Link>
      </div>
      {kids.length > 0 && (
        <ul className="mt-3 flex justify-center gap-4 border-t border-dashed border-line pt-3">
          {kids.map((k) => (
            <Node key={k.id} user={k} childrenOf={childrenOf} />
          ))}
        </ul>
      )}
    </li>
  );
}

export function OrgChart({ members, rootId }: { members: Member[]; rootId: string | null }) {
  const ids = new Set(members.map((m) => m.id));
  const childrenOf = new Map<string | null, Member[]>();
  for (const m of members) {
    const key = m.managerId && ids.has(m.managerId) ? m.managerId : null;
    childrenOf.set(key, [...(childrenOf.get(key) ?? []), m]);
  }
  for (const arr of childrenOf.values()) arr.sort((a, b) => a.name.localeCompare(b.name));

  const roots = rootId
    ? members.filter((m) => m.id === rootId)
    : (childrenOf.get(null) ?? []);

  if (!roots.length) return <p className="text-sm text-neutral-400">No members.</p>;

  return (
    <div className="overflow-x-auto pb-2">
      <ul className="flex min-w-max justify-center gap-8">
        {roots.map((r) => (
          <Node key={r.id} user={r} childrenOf={childrenOf} />
        ))}
      </ul>
    </div>
  );
}
