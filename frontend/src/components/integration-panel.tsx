"use client";
import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Plug, RefreshCw, Unplug } from "lucide-react";
import type { ApiIntegration } from "@/lib/types";

export function IntegrationPanel({ microsoft }: { microsoft: ApiIntegration | null }) {
  const router = useRouter();
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, start] = useTransition();

  async function call(path: string, method: string) {
    const res = await fetch(path, { method });
    if (!res.ok) { setMsg((await res.json().catch(() => ({}))).detail ?? "Failed"); return; }
    router.refresh();
  }

  if (!microsoft) {
    return (
      <button className="btn-primary" onClick={() => { window.location.href = "/api/integrations/microsoft/connect"; }}>
        <Plug className="h-4 w-4" /> Connect Microsoft 365
      </button>
    );
  }
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 text-sm">
        <span className="badge border border-emerald-200 bg-emerald-50 text-emerald-700">{microsoft.status}</span>
        <span className="text-neutral-400 text-xs">since {new Date(microsoft.connectedAt).toLocaleDateString()}</span>
      </div>
      <div className="flex gap-2">
        <button className="btn-ghost" disabled={busy}
          onClick={() => start(async () => {
            setMsg(null);
            const r = await fetch("/api/integrations/microsoft/sync", { method: "POST" });
            const j = await r.json();
            // sync returns 200 with {ingested, error?} even on a soft failure
            if (!r.ok) setMsg(j.detail ?? "Sync failed");
            else if (j.error) setMsg(`Couldn't sync: ${j.error}`);
            else setMsg(`Synced — ${j.ingested ?? 0} new meeting(s).`);
            router.refresh();
          })}>
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />} Sync now
        </button>
        <button className="btn-ghost text-rose-600" onClick={() => call("/api/integrations/microsoft", "DELETE")}>
          <Unplug className="h-4 w-4" /> Disconnect
        </button>
      </div>
      {msg ? <p className="text-xs text-neutral-500">{msg}</p> : null}
    </div>
  );
}
