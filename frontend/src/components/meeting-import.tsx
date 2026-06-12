"use client";
import { useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Sparkles } from "lucide-react";
import { importMeeting } from "@/app/ai-actions";

export function MeetingImport() {
  const router = useRouter();
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [processing, start] = useTransition();
  const formRef = useRef<HTMLFormElement>(null);

  return (
    <form
      ref={formRef}
      action={(fd) =>
        start(async () => {
          const res = await importMeeting(fd);
          if ("error" in res && res.error) { setError(res.error); setResult(null); return; }
          setError(null);
          const r = res as { classification: string; proposalCount: number };
          setResult(`Classified as ${r.classification} — ${r.proposalCount} proposal(s). Nothing applied until you approve.`);
          formRef.current?.reset();
          router.refresh();
        })
      }
      className="space-y-3"
    >
      <div className="flex gap-2">
        <input name="subject" placeholder="Meeting subject" className="input flex-1" />
        <input name="meetingDate" type="date" className="input w-40" />
      </div>
      <input name="attendees" placeholder="Attendees (comma-separated, optional)" className="input w-full" />
      <textarea name="rawText" rows={7}
        placeholder="Paste the transcript (Teams .vtt or plain text)…"
        className="input font-mono text-xs" />
      <div className="flex items-center justify-between gap-3">
        <input type="file" name="file" accept=".vtt,.txt,.text"
          className="text-xs text-neutral-500 file:mr-2 file:rounded-md file:border-0 file:bg-neutral-100 file:px-3 file:py-1.5 file:text-xs file:font-medium" />
        <button className="btn-primary" disabled={processing}>
          {processing ? <><Loader2 className="h-4 w-4 animate-spin" /> Classifying & parsing…</> : <><Sparkles className="h-4 w-4" /> Import & classify</>}
        </button>
      </div>
      {error ? <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{error}</p> : null}
      {result ? <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-700">{result}</p> : null}
    </form>
  );
}
