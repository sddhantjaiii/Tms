import { cookies } from "next/headers";
import { redirect } from "next/navigation";

const BASE = process.env.BACKEND_URL ?? "http://localhost:8000";

export async function api<T = unknown>(path: string, init?: RequestInit): Promise<T> {
  const cookie = (await cookies()).toString();
  const res = await fetch(`${BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      cookie,
      ...(init?.body && !(init.body instanceof FormData)
        ? { "content-type": "application/json" }
        : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (res.status === 401) redirect("/login");
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      msg = (await res.json()).detail ?? msg;
    } catch {}
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export type Me = {
  user: {
    id: string;
    name: string;
    email: string;
    image: string | null;
    roleTitle: string;
    managerId: string | null;
    isAdmin: boolean;
    active: boolean;
    allocationPct: number;
    projectId: string | null;
  };
  isManager: boolean;
  pendingProposals: number;
};

export const getMe = () => api<Me>("/api/me");

/** Session probe that never redirects — for the login page, where a stale
 * cookie must show the form (cookie-presence checks cause redirect loops). */
export async function getMeOrNull(): Promise<Me | null> {
  const cookie = (await cookies()).toString();
  const res = await fetch(`${BASE}/api/me`, { headers: { cookie }, cache: "no-store" });
  return res.ok ? ((await res.json()) as Me) : null;
}
