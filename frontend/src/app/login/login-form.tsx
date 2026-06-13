"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { KeyRound } from "lucide-react";

export function LoginForm() {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setPending(true);
    const form = e.currentTarget;
    const email = (form.elements.namedItem("email") as HTMLInputElement).value;
    const password = (form.elements.namedItem("password") as HTMLInputElement).value;

    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (res.status === 401) {
        setError("Wrong email or password — or your account has no password set yet. Ask your admin if you need access.");
        return;
      }
      if (!res.ok) {
        let msg = `Sign-in failed (${res.status})`;
        try {
          msg = (await res.json()).detail ?? msg;
        } catch {}
        setError(msg);
        return;
      }
      router.push("/");
      router.refresh();
    } catch {
      setError("Network error — please try again.");
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      {error && (
        <p className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          {error}
        </p>
      )}
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label htmlFor="email" className="mb-1 block text-xs font-medium text-neutral-400">Email</label>
          <input
            id="email"
            name="email"
            type="email"
            required
            autoComplete="email"
            placeholder="you@klypup.com"
            disabled={pending}
            className="w-full rounded-lg border border-white/10 bg-white/10 px-3 py-2 text-sm text-white outline-none placeholder:text-neutral-500 focus:border-brand-500 focus:ring-2 focus:ring-brand-500 focus:ring-offset-0 disabled:opacity-50"
          />
        </div>
        <div>
          <label htmlFor="password" className="mb-1 block text-xs font-medium text-neutral-400">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            required
            autoComplete="current-password"
            placeholder="••••••••"
            disabled={pending}
            className="w-full rounded-lg border border-white/10 bg-white/10 px-3 py-2 text-sm text-white outline-none placeholder:text-neutral-500 focus:border-brand-500 focus:ring-2 focus:ring-brand-500 focus:ring-offset-0 disabled:opacity-50"
          />
        </div>
        <button
          disabled={pending}
          className="btn-primary w-full"
        >
          <KeyRound className="h-4 w-4" />
          {pending ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </>
  );
}
