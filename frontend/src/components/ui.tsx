import { cn, initials } from "@/lib/utils";

export function Card({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return <div className={cn("card", className)}>{children}</div>;
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="page-title">{title}</h1>
        {subtitle ? <p className="mt-1 text-sm text-neutral-500">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
    </div>
  );
}

const STATUS_STYLES: Record<string, string> = {
  "On Track": "bg-emerald-50 text-emerald-700 border border-emerald-200",
  Completed: "bg-brand-50 text-brand-700 border border-brand-100",
  Done: "bg-brand-50 text-brand-700 border border-brand-100",
  Delayed: "bg-amber-50 text-amber-700 border border-amber-200",
  "At Risk": "bg-rose-50 text-rose-700 border border-rose-200",
  Blocked: "bg-rose-50 text-rose-700 border border-rose-200",
  "In Progress": "bg-sky-50 text-sky-700 border border-sky-200",
  "Not Started": "bg-neutral-100 text-neutral-500 border border-neutral-200",
  Active: "bg-emerald-50 text-emerald-700 border border-emerald-200",
  pending: "bg-amber-50 text-amber-700 border border-amber-200",
  approved: "bg-emerald-50 text-emerald-700 border border-emerald-200",
  rejected: "bg-neutral-100 text-neutral-500 border border-neutral-200",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span className={cn("badge", STATUS_STYLES[status] ?? "bg-neutral-100 text-neutral-600")}>
      {status}
    </span>
  );
}

export function ScorePill({ score }: { score: string | number | null }) {
  if (score == null) return <span className="text-neutral-400">—</span>;
  const n = Number(score);
  const tone =
    n >= 4.5
      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
      : n >= 3.5
        ? "bg-sky-50 text-sky-700 border-sky-200"
        : n >= 2.5
          ? "bg-amber-50 text-amber-700 border-amber-200"
          : "bg-rose-50 text-rose-700 border-rose-200";
  return <span className={cn("badge border font-semibold tabular-nums", tone)}>{n.toFixed(1)}</span>;
}

const AVATAR_COLORS = [
  "bg-indigo-500",
  "bg-emerald-500",
  "bg-amber-500",
  "bg-rose-500",
  "bg-sky-500",
  "bg-violet-500",
  "bg-teal-500",
];

export function Avatar({
  name,
  size = "md",
  className,
}: {
  name: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  const idx = name.split("").reduce((a, c) => a + c.charCodeAt(0), 0) % AVATAR_COLORS.length;
  const sizes = {
    sm: "h-7 w-7 text-[10px]",
    md: "h-9 w-9 text-xs",
    lg: "h-14 w-14 text-lg",
  };
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-white",
        AVATAR_COLORS[idx],
        sizes[size],
        className
      )}
    >
      {initials(name)}
    </span>
  );
}

export function Stat({
  label,
  value,
  hint,
  tone,
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
  tone?: "good" | "warn" | "bad";
}) {
  return (
    <Card className="card-pad">
      <div className="text-xs font-medium uppercase tracking-wider text-neutral-400">{label}</div>
      <div
        className={cn(
          "mt-1.5 text-2xl font-semibold tabular-nums tracking-tight",
          tone === "good" && "text-emerald-600",
          tone === "warn" && "text-amber-600",
          tone === "bad" && "text-rose-600"
        )}
      >
        {value}
      </div>
      {hint ? <div className="mt-1 text-xs text-neutral-400">{hint}</div> : null}
    </Card>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-line py-10 text-center">
      <p className="text-sm font-medium text-neutral-500">{title}</p>
      {hint ? <p className="mt-1 text-xs text-neutral-400">{hint}</p> : null}
    </div>
  );
}

export function ProgressBar({ value }: { value: number }) {
  const v = Math.max(0, Math.min(100, value));
  const tone = v >= 100 ? "bg-emerald-500" : v >= 60 ? "bg-brand-500" : v >= 30 ? "bg-amber-500" : "bg-neutral-300";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-full max-w-[120px] overflow-hidden rounded-full bg-neutral-100">
        <div className={cn("h-full rounded-full", tone)} style={{ width: `${v}%` }} />
      </div>
      <span className="text-xs tabular-nums text-neutral-500">{v}%</span>
    </div>
  );
}
