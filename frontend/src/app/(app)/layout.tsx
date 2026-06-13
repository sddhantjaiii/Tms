import Link from "next/link";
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
  CalendarDays,
  Plug,
  Award,
  MessageSquareHeart,
  Layers,
  Target,
} from "lucide-react";
import { getMe } from "@/lib/api";
import { Avatar } from "@/components/ui";
import { NavLink } from "@/components/nav-link";
import { MobileNavShell } from "@/components/mobile-nav";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const { user: me, isManager: manager, pendingProposals } = await getMe();

  const nav = [
    { href: "/", label: "Dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
    { href: "/standups", label: "Standups", icon: <Sun className="h-4 w-4" /> },
    { href: "/tasks", label: "Tasks", icon: <ClipboardList className="h-4 w-4" /> },
    { href: "/tracker", label: "Monthly Tracker", icon: <Table2 className="h-4 w-4" /> },
    { href: "/goals", label: "Goals", icon: <Target className="h-4 w-4" /> },
    { href: "/team", label: "Team", icon: <Users className="h-4 w-4" /> },
    { href: "/recognition", label: "Recognition", icon: <Award className="h-4 w-4" /> },
    { href: "/feedback", label: "Feedback", icon: <MessageSquareHeart className="h-4 w-4" /> },
    { href: "/wall", label: "Wall", icon: <Sparkles className="h-4 w-4" /> },
    { href: "/chat", label: "Copilot", icon: <Sparkles className="h-4 w-4" /> },
    { href: "/integrations", label: "Integrations", icon: <Plug className="h-4 w-4" /> },
    ...(manager
      ? [
          {
            href: "/assistant",
            label: "AI Assistant",
            icon: <Sparkles className="h-4 w-4" />,
            badge: pendingProposals || undefined,
          },
          { href: "/calendar", label: "Calendar", icon: <CalendarDays className="h-4 w-4" /> },
          { href: "/rollups", label: "Rollups", icon: <Layers className="h-4 w-4" /> },
          { href: "/audit", label: "Activity Log", icon: <ScrollText className="h-4 w-4" /> },
        ]
      : []),
    ...(me.isAdmin
      ? [{ href: "/admin", label: "Admin", icon: <Settings className="h-4 w-4" /> }]
      : []),
  ];

  const sidebar = (
    <aside className="flex h-full w-60 flex-col bg-[#15171c] px-4 py-5">
      <Link href="/" className="mb-7 flex items-center gap-2.5 px-2 text-white">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600">
          <Activity className="h-4 w-4" />
        </span>
        <span className="text-lg font-semibold tracking-tight">Pulse</span>
      </Link>

      <nav className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto">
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
              const { cookies } = await import("next/headers");
              (await cookies()).delete("pulse_session");
              const { redirect } = await import("next/navigation");
              redirect("/login");
            }}
          >
            <button
              className="flex h-9 w-9 items-center justify-center rounded-md text-neutral-400 transition-colors hover:bg-white/10 hover:text-white"
              title="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </form>
        </div>
      </div>
    </aside>
  );

  return (
    <div className="flex min-h-screen flex-col">
      <MobileNavShell sidebar={sidebar}>
        <main className="flex-1 px-4 pb-7 pt-14 md:ml-60 md:px-8 md:pt-7">
          <div className="mx-auto max-w-6xl">{children}</div>
        </main>
      </MobileNavShell>
    </div>
  );
}
