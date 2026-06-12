"use client";

import { useState, useTransition } from "react";
import { Sparkles, Copy, Check } from "lucide-react";
import { generateTeamDigest } from "@/app/ai-actions";

export function DigestPanel() {
  const [pending, start] = useTransition();
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  return (
    <div>
      <button
        className="btn-ghost w-full"
        disabled={pending}
        onClick={() =>
          start(async () => {
            setError(null);
            const res = await generateTeamDigest();
            if (res.error) setError(res.error);
            else setText(res.text ?? null);
          })
        }
      >
        <Sparkles className="h-4 w-4 text-brand-600" />
        {pending ? "Thinking…" : text ? "Regenerate digest" : "Generate AI team digest"}
      </button>
      {error ? (
        <p className="mt-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{error}</p>
      ) : null}
      {text ? (
        <div className="relative mt-3 rounded-xl border border-line bg-neutral-50 p-4">
          <button
            className="absolute right-2 top-2 rounded-md p-1.5 text-neutral-400 hover:bg-white hover:text-ink"
            title="Copy"
            onClick={async () => {
              await navigator.clipboard.writeText(text);
              setCopied(true);
              setTimeout(() => setCopied(false), 1500);
            }}
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
          </button>
          <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-neutral-700">{text}</pre>
        </div>
      ) : null}
    </div>
  );
}
