import { redirect } from "next/navigation";
import { AuthError } from "next-auth";
import { Activity, KeyRound } from "lucide-react";
import { auth, signIn } from "@/auth";
import { entraEnabled } from "@/auth.config";

export const metadata = { title: "Sign in" };

async function loginWithPassword(formData: FormData) {
  "use server";
  try {
    await signIn("credentials", {
      email: String(formData.get("email") ?? ""),
      password: String(formData.get("password") ?? ""),
      redirectTo: "/",
    });
  } catch (e) {
    if (e instanceof AuthError) {
      redirect("/login?error=credentials");
    }
    throw e; // NEXT_REDIRECT on success
  }
}

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const session = await auth();
  const { error } = await searchParams;
  if (session?.user?.id && !error) redirect("/");
  const withMicrosoft = entraEnabled();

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
          {error === "credentials" && (
            <p className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
              Wrong email or password — or your account has no password set yet. Ask your
              admin if you need access.
            </p>
          )}
          {error === "not-provisioned" && (
            <p className="mb-4 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
              Your account isn&apos;t registered in Pulse. Ask an admin to add you in Admin → Users.
            </p>
          )}
          {error === "deactivated" && (
            <p className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
              Your account has been deactivated. Contact your admin.
            </p>
          )}

          <form action={loginWithPassword} className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-neutral-400">Email</label>
              <input
                name="email"
                type="email"
                required
                autoComplete="email"
                placeholder="you@klypup.com"
                className="w-full rounded-lg border border-white/10 bg-white/10 px-3 py-2 text-sm text-white outline-none placeholder:text-neutral-500 focus:border-brand-500"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-neutral-400">Password</label>
              <input
                name="password"
                type="password"
                required
                autoComplete="current-password"
                placeholder="••••••••"
                className="w-full rounded-lg border border-white/10 bg-white/10 px-3 py-2 text-sm text-white outline-none placeholder:text-neutral-500 focus:border-brand-500"
              />
            </div>
            <button className="btn w-full bg-brand-600 text-white hover:bg-brand-700">
              <KeyRound className="h-4 w-4" /> Sign in
            </button>
          </form>

          {withMicrosoft ? (
            <>
              <div className="my-4 flex items-center gap-3 text-[10px] uppercase tracking-wider text-neutral-500">
                <span className="h-px flex-1 bg-white/10" /> or <span className="h-px flex-1 bg-white/10" />
              </div>
              <form
                action={async () => {
                  "use server";
                  await signIn("microsoft-entra-id", { redirectTo: "/" });
                }}
              >
                <button className="btn w-full bg-white text-neutral-900 hover:bg-neutral-200">
                  <svg viewBox="0 0 21 21" className="h-4 w-4" aria-hidden>
                    <rect x="1" y="1" width="9" height="9" fill="#f25022" />
                    <rect x="11" y="1" width="9" height="9" fill="#7fba00" />
                    <rect x="1" y="11" width="9" height="9" fill="#00a4ef" />
                    <rect x="11" y="11" width="9" height="9" fill="#ffb900" />
                  </svg>
                  Continue with Microsoft
                </button>
              </form>
            </>
          ) : null}

          <p className="mt-4 text-center text-[11px] leading-relaxed text-neutral-500">
            Accounts are created by your admin. You&apos;ll see yourself and everyone who
            reports up to you.
          </p>
        </div>
      </div>
    </main>
  );
}
