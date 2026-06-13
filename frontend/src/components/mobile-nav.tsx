"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Activity, Menu } from "lucide-react";

export function MobileNavShell({
  sidebar,
  children,
}: {
  sidebar: React.ReactNode;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();

  // Close the drawer whenever the route changes.
  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  return (
    <>
      {/* Mobile top bar — hidden at md+ where the sidebar is always visible */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between bg-[#15171c] px-4 text-white md:hidden">
        <button
          type="button"
          aria-label="Open menu"
          aria-expanded={open}
          onClick={() => setOpen(true)}
          className="-ml-2 flex h-11 w-11 items-center justify-center rounded-md text-neutral-400 transition-colors hover:bg-white/10 hover:text-white"
        >
          <Menu className="h-5 w-5" />
        </button>
        <span className="flex items-center gap-2 text-lg font-semibold tracking-tight">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600">
            <Activity className="h-4 w-4" />
          </span>
          Pulse
        </span>
        {/* Spacer to keep the wordmark visually centered against the menu button */}
        <span className="h-11 w-11" aria-hidden="true" />
      </header>

      {/* Drawer/sidebar. Slides in on mobile, always visible at md+. */}
      <div
        className={
          "fixed inset-y-0 left-0 z-30 transition-transform md:translate-x-0 " +
          (open ? "translate-x-0" : "-translate-x-full")
        }
      >
        {sidebar}
      </div>

      {/* Backdrop, only on mobile when the drawer is open */}
      {open ? (
        <div
          className="fixed inset-0 z-20 bg-black/40 md:hidden"
          aria-hidden="true"
          onClick={() => setOpen(false)}
        />
      ) : null}

      {children}
    </>
  );
}
