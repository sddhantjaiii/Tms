import Link from "next/link";
import { and, count, eq, inArray } from "drizzle-orm";
import {
  Activity,
  LayoutDashboard,
  Users,
  ClipboardList,
  Sun,
  Sparkles,
  Table2,
  ScrollText,
  Settings,
  LogOut,
} from "lucide-react";
import { signOut } from "@/auth";
import { db, schema } from "@/db";
import { getCurrentUser, getVisibleUserIds, isManager } from "@/lib/rbac";
import { Avatar } from "@/components/ui";
import { NavLink } from "@/components/nav-link";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const me = await getCurrentUser();
  const manager = await isManager(me);

  let pendingProposals = 0;
  if (manager) {
    const visible = await getVisibleUserIds(me);
    const [row] = await db
      .select({ n: count() })
      .from(schema.aiProposals)
      .where(eq(schema.aiProposals.status, "pending"));
    // Admins review everything; managers only their subtree.
    if (me.isAdmin) {
      pendingProposals = row?.n ?? 0;
    } else if (visible.length) {
      const [scoped] = await db
        .select({ n: count() })
        .from(schema.aiProposals)
        .where(
          and(
            eq(schema.aiProposals.status, "pending"),
            inArray(schema.aiProposals.userId, visible)
          )
        );
      pendingProposals = scoped?.n ?? 0;
    }
  }

  const nav = [
    { href: "/", label: "Dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
    { href: "/standups", label: "Standups", icon: <Sun className="h-4 w-4" /> },
    { href: "/tasks", label: "Tasks", icon: <ClipboardList className="h-4 w-4" /> },
    { href: "/tracker", label: "Monthly Tracker", icon: <Table2 className="h-4 w-4" /> },
    { href: "/team", label: "Team", icon: <Users className="h-4 w-4" /> },
    ...(manager
      ? [
          {
            href: "/assistant",
            label: "AI Assistant",
            icon: <Sparkles className="h-4 w-4" />,
            badge: pendingProposals || undefined,
          },
          { href: "/audit", label: "Activity Log", icon: <ScrollText className="h-4 w-4" /> },
        ]
      : []),
    ...(me.isAdmin
      ? [{ href: "/admin", label: "Admin", icon: <Settings className="h-4 w-4" /> }]
      : []),
  ];

  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-20 flex w-60 flex-col bg-[#15171c] px-4 py-5">
        <Link href="/" className="mb-7 flex items-center gap-2.5 px-2 text-white">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600">
            <Activity className="h-4 w-4" />
          </span>
          <span className="text-lg font-semibold tracking-tight">Pulse</span>
        </Link>

        <nav className="flex flex-1 flex-col gap-1">
          {nav.map((item) => (
            <NavLink key={item.href} href={item.href} badge={"badge" in item ? item.badge : undefined}>
              {item.icon}
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-4 border-t border-white/10 pt-4">
          <div className="flex items-center gap-2.5 px-2">
            <Avatar name={me.name} size="sm" />
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-medium text-white">{me.name}</div>
              <div className="truncate text-[11px] text-neutral-400">{me.roleTitle}</div>
            </div>
            <form
              action={async () => {
                "use server";
                await signOut({ redirectTo: "/login" });
              }}
            >
              <button
                className="rounded-md p-1.5 text-neutral-400 transition-colors hover:bg-white/10 hover:text-white"
                title="Sign out"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </form>
          </div>
        </div>
      </aside>

      <main className="ml-60 flex-1 px-8 py-7">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
