import { redirect } from "next/navigation";
import { Activity } from "lucide-react";
import { getMeOrNull } from "@/lib/api";
import { LoginForm } from "./login-form";

export const metadata = { title: "Sign in" };

export default async function LoginPage() {
  // validate against the backend — a stale cookie must show the form, not
  // bounce back to / (which would 401 → /login → / in a loop)
  if (await getMeOrNull()) redirect("/");

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#101218] p-6">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex items-center justify-center gap-2.5 text-white">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-600">
            <Activity className="h-5 w-5" />
          </span>
          <div>
            <div className="text-xl font-semibold tracking-tight">Pulse</div>
            <div className="text-xs text-neutral-400">Klypup team management</div>
          </div>
        </div>

        <div className="rounded-2xl border border-white/10 bg-white/5 p-6 backdrop-blur">
          <LoginForm />

          <p className="mt-4 text-center text-[11px] leading-relaxed text-neutral-500">
            Accounts are created by your admin. You&apos;ll see yourself and everyone who
            reports up to you.
          </p>
        </div>
      </div>
    </main>
  );
}
