"use client";

import { Fragment, useTransition } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Loader2, RefreshCw, Sparkles } from "lucide-react";
import { refreshBrief } from "@/app/insights-actions";
import { Card } from "@/components/ui";
import type { ApiBrief } from "@/lib/types";

/** Map a brief source ref to the in-app page it links to. */
function sourceHref(entity: string, entityId: string): string {
  switch (entity) {
    case "task":
      return "/tasks";
    case "standup":
      return "/standups";
    case "meeting":
      return "/calendar";
    case "review":
    case "user":
      return `/team/${entityId}`;
    default:
      return `/team/${entityId}`;
  }
}

/** Render inline **bold** segments inside a single line of text. */
function renderInline(text: string, keyBase: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={`${keyBase}-${i}`} className="font-semibold text-ink">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <Fragment key={`${keyBase}-${i}`}>{part}</Fragment>;
  });
}

/**
 * Tiny markdown renderer — no dependency. Handles:
 *  - "## " / "### " headings
 *  - "- " (and "* ") bullet lists
 *  - **bold** inline
 *  - blank lines as spacing, everything else as a paragraph
 */
function Markdown({ md }: { md: string }) {
  const lines = md.replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let bullets: string[] = [];

  const flushBullets = () => {
    if (bullets.length === 0) return;
    const items = bullets;
    bullets = [];
    blocks.push(
      <ul key={`ul-${blocks.length}`} className="my-2 ml-1 space-y-1.5">
        {items.map((b, i) => (
          <li key={i} className="flex gap-2 text-sm leading-relaxed text-neutral-700">
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-400" />
            <span>{renderInline(b, `li-${blocks.length}-${i}`)}</span>
          </li>
        ))}
      </ul>
    );
  };

  lines.forEach((raw, idx) => {
    const line = raw.trimEnd();
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);
    if (bullet) {
      bullets.push(bullet[1]);
      return;
    }
    flushBullets();
    if (line.trim() === "") return;

    const h3 = line.match(/^###\s+(.*)$/);
    const h2 = line.match(/^##\s+(.*)$/);
    const h1 = line.match(/^#\s+(.*)$/);
    if (h3) {
      blocks.push(
        <h4 key={idx} className="mb-1 mt-3 text-xs font-semibold uppercase tracking-wide text-neutral-500">
          {renderInline(h3[1], `h3-${idx}`)}
        </h4>
      );
    } else if (h2) {
      blocks.push(
        <h3 key={idx} className="mb-1 mt-4 text-sm font-semibold text-ink">
          {renderInline(h2[1], `h2-${idx}`)}
        </h3>
      );
    } else if (h1) {
      blocks.push(
        <h2 key={idx} className="mb-2 mt-3 text-base font-semibold text-ink">
          {renderInline(h1[1], `h1-${idx}`)}
        </h2>
      );
    } else {
      blocks.push(
        <p key={idx} className="my-1.5 text-sm leading-relaxed text-neutral-700">
          {renderInline(line, `p-${idx}`)}
        </p>
      );
    }
  });
  flushBullets();

  return <div>{blocks}</div>;
}

function RefreshButton({
  kind,
  label,
  variant = "ghost",
}: {
  kind: string;
  label: string;
  variant?: "ghost" | "primary";
}) {
  const router = useRouter();
  const [pending, start] = useTransition();
  return (
    <button
      className={variant === "primary" ? "btn-primary" : "btn-ghost"}
      disabled={pending}
      onClick={() =>
        start(async () => {
          const fd = new FormData();
          fd.set("kind", kind);
          await refreshBrief(fd);
          router.refresh();
        })
      }
    >
      {pending ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
      {pending ? "Generating…" : label}
    </button>
  );
}

export function BriefHero({
  brief,
  kind,
  greeting,
}: {
  brief: ApiBrief | null;
  kind: string;
  greeting: string;
}) {
  if (!brief) {
    return (
      <Card className="card-pad mb-6">
        <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-600">
              <Sparkles className="h-5 w-5" />
            </span>
            <div>
              <h1 className="page-title">{greeting}</h1>
              <p className="mt-1 text-sm text-neutral-500">
                Your AI {kind} brief isn&apos;t ready yet — generate it to see what needs your attention.
              </p>
            </div>
          </div>
          <RefreshButton kind={kind} label="Generate your brief" variant="primary" />
        </div>
      </Card>
    );
  }

  const refs = brief.sourceRefs ?? [];

  return (
    <Card className="card-pad mb-6">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-600">
            <Sparkles className="h-4 w-4" />
          </span>
          <div>
            <h1 className="page-title">{greeting}</h1>
            <p className="mt-0.5 text-xs text-neutral-400">
              Your {brief.kind} brief · updated{" "}
              {new Date(brief.generatedAt).toLocaleString("en-US", {
                month: "short",
                day: "numeric",
                hour: "numeric",
                minute: "2-digit",
              })}
            </p>
          </div>
        </div>
        <RefreshButton kind={kind} label="Refresh" />
      </div>

      <Markdown md={brief.contentMd} />

      {refs.length > 0 ? (
        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line/70 pt-3">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-neutral-400">
            Sources
          </span>
          {refs.map((ref, i) => (
            <Link
              key={`${ref.entity}-${ref.entityId}-${i}`}
              href={sourceHref(ref.entity, ref.entityId)}
              className="badge border border-line bg-neutral-50 text-neutral-600 hover:bg-white hover:text-brand-600"
            >
              {ref.label}
            </Link>
          ))}
        </div>
      ) : null}
    </Card>
  );
}
