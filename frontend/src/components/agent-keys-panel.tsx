"use client";

import { useEffect, useState, useTransition } from "react";
import { Check, Copy, KeyRound, Loader2, Plus, Trash2 } from "lucide-react";
import { createAgentKey, deleteAgentKey } from "@/app/goals-actions";
import { EmptyState } from "@/components/ui";
import type { ApiAgentKey } from "@/lib/types";

export function AgentKeysPanel() {
  const [keys, setKeys] = useState<ApiAgentKey[] | null>(null);
  const [label, setLabel] = useState("");
  const [freshKey, setFreshKey] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [busy, start] = useTransition();

  async function load() {
    try {
      const res = await fetch("/api/agent-keys");
      setKeys(res.ok ? await res.json() : []);
    } catch {
      setKeys([]);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  function onCreate() {
    setErr(null);
    setFreshKey(null);
    setCopied(false);
    start(async () => {
      try {
        const fd = new FormData();
        if (label.trim()) fd.set("label", label.trim());
        const res = await createAgentKey(fd);
        setFreshKey(res.key);
        setLabel("");
        await load();
      } catch (e) {
        setErr(e instanceof Error ? e.message : "Couldn't create key");
      }
    });
  }

  function onRevoke(id: string) {
    start(async () => {
      const fd = new FormData();
      fd.set("id", id);
      await deleteAgentKey(fd);
      await load();
    });
  }

  return (
    <div className="space-y-3">
      <p className="text-xs leading-relaxed text-neutral-500">
        Agent keys let an external agent file standups on your behalf via{" "}
        <code className="rounded bg-neutral-100 px-1 py-0.5 text-[11px]">POST /api/agent/standup</code> with the{" "}
        <code className="rounded bg-neutral-100 px-1 py-0.5 text-[11px]">X-Agent-Key</code> header. The raw key is
        shown only once — store it securely.
      </p>

      <div className="flex items-center gap-2">
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="Label (optional), e.g. Standup bot"
          className="input text-sm"
          disabled={busy}
        />
        <button className="btn-primary whitespace-nowrap" onClick={onCreate} disabled={busy}>
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />} Create key
        </button>
      </div>

      {err ? <p className="text-xs text-rose-600">{err}</p> : null}

      {freshKey ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
          <div className="mb-1 text-xs font-semibold text-amber-800">
            Copy this key now — it won&apos;t be shown again.
          </div>
          <div className="flex items-center gap-2">
            <code className="flex-1 break-all rounded-md border border-amber-200 bg-white px-2 py-1.5 text-xs">
              {freshKey}
            </code>
            <button
              className="btn-ghost shrink-0 px-2.5 py-1.5 text-xs"
              onClick={() => {
                navigator.clipboard?.writeText(freshKey).then(
                  () => {
                    setCopied(true);
                    setTimeout(() => setCopied(false), 1500);
                  },
                  () => {},
                );
              }}
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
        </div>
      ) : null}

      {keys === null ? (
        <p className="text-xs text-neutral-400">Loading keys…</p>
      ) : keys.length === 0 ? (
        <EmptyState title="No agent keys yet" hint="Create one to let an agent file standups as you." />
      ) : (
        <ul className="divide-y divide-line/60 rounded-lg border border-line">
          {keys.map((k) => (
            <li key={k.id} className="flex items-center gap-3 px-3 py-2.5">
              <KeyRound className="h-4 w-4 shrink-0 text-neutral-400" />
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium">{k.label ?? "Unnamed key"}</div>
                <div className="text-[11px] text-neutral-400">
                  Created {new Date(k.createdAt).toLocaleDateString()}
                  {k.lastUsedAt ? ` · last used ${new Date(k.lastUsedAt).toLocaleDateString()}` : " · never used"}
                </div>
              </div>
              {!k.active ? <span className="badge bg-neutral-100 text-neutral-400">revoked</span> : null}
              <button
                className="btn-ghost shrink-0 px-2.5 py-1.5 text-xs text-rose-600"
                onClick={() => onRevoke(k.id)}
                disabled={busy}
                aria-label="Revoke key"
              >
                <Trash2 className="h-3.5 w-3.5" /> Revoke
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
