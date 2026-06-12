"use client";

import { useState } from "react";
import { Inbox, Send } from "lucide-react";
import { cn, dateLabel } from "@/lib/utils";
import { EmptyState } from "@/components/ui";
import type { ApiFeedback } from "@/lib/types";

const TYPE_LABELS: Record<string, string> = {
  top_down: "Top-down",
  peer: "Peer",
  kudos: "Kudos",
  upward: "Upward",
};

function FeedbackCard({ f, box }: { f: ApiFeedback; box: "received" | "given" }) {
  const ratings = f.ratings ? Object.entries(f.ratings) : [];
  return (
    <li className="rounded-xl border border-line/70 p-3">
      <div className="mb-1.5 flex items-center gap-2 text-[11px] text-neutral-400">
        <span className="badge bg-neutral-100 text-neutral-600">{TYPE_LABELS[f.type] ?? f.type}</span>
        {box === "received"
          ? <span>from {f.fromUserName}</span>
          : <span>to {f.toUserName}</span>}
        {f.anonymous ? <span className="rounded bg-neutral-100 px-1.5 py-0.5 text-neutral-500">anonymous</span> : null}
        <span className="ml-auto">{dateLabel(f.createdAt.slice(0, 10))}</span>
      </div>
      {f.body ? <p className="text-sm text-neutral-700">{f.body}</p> : null}
      {ratings.length > 0 ? (
        <div className="mt-1.5 flex flex-wrap gap-1.5">
          {ratings.map(([key, score]) => (
            <span key={key} className="badge bg-neutral-100 text-neutral-600 tabular-nums">
              {key} · {score}/5
            </span>
          ))}
        </div>
      ) : null}
    </li>
  );
}

export function FeedbackInbox({
  received,
  given,
}: {
  received: ApiFeedback[];
  given: ApiFeedback[];
}) {
  const [box, setBox] = useState<"received" | "given">("received");
  const list = box === "received" ? received : given;

  return (
    <div>
      <div className="mb-4 flex gap-1 rounded-lg bg-neutral-100 p-1">
        <button
          className={cn(
            "flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium",
            box === "received" ? "bg-white shadow-card" : "text-neutral-500"
          )}
          onClick={() => setBox("received")}
        >
          <Inbox className="h-3.5 w-3.5" /> Received ({received.length})
        </button>
        <button
          className={cn(
            "flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium",
            box === "given" ? "bg-white shadow-card" : "text-neutral-500"
          )}
          onClick={() => setBox("given")}
        >
          <Send className="h-3.5 w-3.5" /> Given ({given.length})
        </button>
      </div>

      {list.length === 0 ? (
        <EmptyState
          title={box === "received" ? "No feedback received yet" : "You haven't given feedback yet"}
        />
      ) : (
        <ul className="space-y-2">
          {list.map((f) => (
            <FeedbackCard key={f.id} f={f} box={box} />
          ))}
        </ul>
      )}
    </div>
  );
}
