"use client";

import { useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { CalendarSearch, ClipboardPaste, Loader2, Video } from "lucide-react";
import {
  importTeamsTranscript,
  listTeamsTranscripts,
  processPastedTranscript,
} from "@/app/ai-actions";
import { cn } from "@/lib/utils";

type TeamsItem = {
  subject: string;
  start: string;
  meetingId: string;
  transcriptId: string;
  createdDateTime: string;
};

export function TranscriptImport() {
  const router = useRouter();
  const [tab, setTab] = useState<"teams" | "paste">("teams");
  const [items, setItems] = useState<TeamsItem[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [listing, startListing] = useTransition();
  const [processing, startProcessing] = useTransition();
  const formRef = useRef<HTMLFormElement>(null);
  const [kind, setKind] = useState<"morning" | "evening" | "other">("morning");

  function finish(res: { error?: string; ok?: boolean; proposalCount?: number }) {
    if (res.error) {
      setError(res.error);
      setResult(null);
    } else {
      setError(null);
      setResult(
        `Transcript processed — ${res.proposalCount ?? 0} proposed update${(res.proposalCount ?? 0) === 1 ? "" : "s"} below. Nothing is applied until you approve it.`
      );
      formRef.current?.reset();
      router.refresh();
    }
  }

  return (
    <div>
      <div className="mb-4 flex gap-1 rounded-lg bg-neutral-100 p-1">
        <button
          className={cn(
            "flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium",
            tab === "teams" ? "bg-white shadow-card" : "text-neutral-500"
          )}
          onClick={() => setTab("teams")}
        >
          <Video className="h-3.5 w-3.5" /> From Microsoft Teams
        </button>
        <button
          className={cn(
            "flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium",
            tab === "paste" ? "bg-white shadow-card" : "text-neutral-500"
          )}
          onClick={() => setTab("paste")}
        >
          <ClipboardPaste className="h-3.5 w-3.5" /> Paste / upload
        </button>
      </div>

      <div className="mb-3 flex items-center gap-2">
        <label className="text-xs font-medium text-neutral-500">Standup type:</label>
        {(["morning", "evening", "other"] as const).map((k) => (
          <button
            key={k}
            onClick={() => setKind(k)}
            className={cn(
              "badge border",
              kind === k
                ? "border-brand-200 bg-brand-50 text-brand-700"
                : "border-line bg-white text-neutral-500"
            )}
          >
            {k}
          </button>
        ))}
      </div>

      {tab === "teams" ? (
        <div>
          <button
            className="btn-ghost w-full"
            disabled={listing}
            onClick={() =>
              startListing(async () => {
                setListError(null);
                const res = await listTeamsTranscripts(7);
                setItems(res.items as TeamsItem[]);
                if (res.error) setListError(res.error);
              })
            }
          >
            {listing ? <Loader2 className="h-4 w-4 animate-spin" /> : <CalendarSearch className="h-4 w-4" />}
            {listing ? "Checking your Teams meetings…" : "Find transcripts (last 7 days)"}
          </button>
          {listError ? (
            <p className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs leading-relaxed text-amber-800">{listError}</p>
          ) : null}
          {items && items.length > 0 ? (
            <ul className="mt-3 space-y-2">
              {items.map((it) => (
                <li
                  key={it.transcriptId}
                  className="flex items-center gap-3 rounded-xl border border-line px-3 py-2"
                >
                  <Video className="h-4 w-4 shrink-0 text-brand-600" />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium">{it.subject}</div>
                    <div className="text-[11px] text-neutral-400">
                      {new Date(it.start).toLocaleString()}
                    </div>
                  </div>
                  <button
                    className="btn-primary px-3 py-1.5 text-xs"
                    disabled={processing}
                    onClick={() =>
                      startProcessing(async () => {
                        try {
                          const res = await importTeamsTranscript({
                            meetingId: it.meetingId,
                            transcriptId: it.transcriptId,
                            subject: it.subject,
                            date: it.start.slice(0, 10),
                            kind,
                          });
                          finish(res);
                        } catch (e) {
                          setError(e instanceof Error ? e.message : "Import failed");
                        }
                      })
                    }
                  >
                    {processing ? "Processing…" : "Import & parse"}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : (
        <form
          ref={formRef}
          action={(fd) =>
            startProcessing(async () => {
              fd.set("kind", kind);
              const res = await processPastedTranscript(fd);
              finish(res);
            })
          }
          className="space-y-3"
        >
          <div className="flex gap-2">
            <input name="subject" placeholder="Meeting subject (optional)" className="input flex-1" />
            <input name="meetingDate" type="date" className="input w-40" />
          </div>
          <textarea
            name="rawText"
            rows={7}
            placeholder={`Paste the transcript here — Teams .vtt content or plain text like:\n\nSiddhant: Yesterday I finished the eval harness, today fine-tuning runs.\nParas: Still blocked on the backend API definitions…`}
            className="input font-mono text-xs"
          />
          <div className="flex items-center justify-between gap-3">
            <input
              type="file"
              name="file"
              accept=".vtt,.txt,.text"
              className="text-xs text-neutral-500 file:mr-2 file:rounded-md file:border-0 file:bg-neutral-100 file:px-3 file:py-1.5 file:text-xs file:font-medium"
            />
            <button className="btn-primary" disabled={processing}>
              {processing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Parsing with AI…
                </>
              ) : (
                "Process transcript"
              )}
            </button>
          </div>
        </form>
      )}

      {error ? (
        <p className="mt-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs leading-relaxed text-rose-700">{error}</p>
      ) : null}
      {result ? (
        <p className="mt-3 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs leading-relaxed text-emerald-700">{result}</p>
      ) : null}
    </div>
  );
}
