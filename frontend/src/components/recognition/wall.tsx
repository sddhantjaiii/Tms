import {
  Award as AwardIcon,
  Heart,
  Rocket,
  ShieldCheck,
  Users,
  Zap,
  Sprout,
  Sparkles,
  TrendingUp,
  Trophy,
  type LucideIcon,
} from "lucide-react";
import { Avatar } from "@/components/ui";
import { cn } from "@/lib/utils";
import type { ApiAward, ApiLeaderboardRow } from "@/lib/types";

/* The six company values map to a lucide glyph (the codebase's icon system)
 * plus the prototype's `bdg-*` colour class. We key off the value `key` and
 * fall back to the award's tabler class / a trophy for anything unseeded. */
const VALUE_ICON: Record<string, LucideIcon> = {
  customer_first: Heart,
  velocity: Rocket,
  ownership: ShieldCheck,
  people: Users,
  be_bold: Zap,
  community: Sprout,
};

const TI_ICON: Record<string, LucideIcon> = {
  "ti-heart": Heart,
  "ti-rocket": Rocket,
  "ti-shield-check": ShieldCheck,
  "ti-users": Users,
  "ti-bolt": Zap,
  "ti-plant-2": Sprout,
};

function valueIcon(key: string, icon: string): LucideIcon {
  return VALUE_ICON[key] ?? TI_ICON[icon] ?? Trophy;
}

const RANK_TONE = [
  "from-amber-300 to-amber-500 text-amber-950", // 1
  "from-neutral-200 to-neutral-400 text-neutral-800", // 2
  "from-orange-200 to-orange-400 text-orange-950", // 3
];

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.round(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.round(hrs / 24);
  if (days < 7) return `${days}d ago`;
  const wks = Math.round(days / 7);
  return `${wks}w ago`;
}

export function Wall({
  awards,
  leaderboard,
}: {
  awards: ApiAward[];
  leaderboard: ApiLeaderboardRow[];
}) {
  // "Rising value this week" — the value with the most awards issued in the
  // last 7 days, with a share-of-week so the highlight feels earned.
  const cutoff = Date.now() - WEEK_MS;
  const thisWeek = awards.filter(
    (a) => new Date(a.issuedAt ?? a.createdAt).getTime() >= cutoff
  );
  const weekByValue = new Map<string, { count: number; sample: ApiAward }>();
  for (const a of thisWeek) {
    const cur = weekByValue.get(a.valueKey);
    if (cur) cur.count += 1;
    else weekByValue.set(a.valueKey, { count: 1, sample: a });
  }
  const rising = [...weekByValue.entries()].sort((x, y) => y[1].count - x[1].count)[0];
  const risingShare = rising ? Math.round((rising[1].count / thisWeek.length) * 100) : 0;

  const ranked = leaderboard.filter((r) => r.count > 0).slice(0, 8);
  const topCount = ranked[0]?.count ?? 1;

  return (
    <div className="wall">
      <style>{wallKeyframes}</style>

      {/* ── Gradient hero ─────────────────────────────────────────────── */}
      <header className="wall-hero relative overflow-hidden rounded-[28px] border border-line px-8 py-10 sm:px-10 sm:py-12">
        <div className="wall-hero-orbs pointer-events-none absolute inset-0" aria-hidden />
        <div className="relative">
          <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/40 bg-white/30 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700 backdrop-blur">
            <Sparkles className="h-3.5 w-3.5" />
            Recognition wall
          </div>
          <h1 className="max-w-2xl text-4xl font-semibold leading-[1.05] tracking-tight text-ink sm:text-5xl">
            The work we&rsquo;re proud of.
          </h1>
          <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-neutral-600">
            Every public badge the team has issued — live, and in motion. Keep
            shipping; keep cheering each other on.
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-x-7 gap-y-2 text-sm text-neutral-600">
            <span className="inline-flex items-baseline gap-1.5">
              <span className="text-2xl font-semibold tabular-nums text-ink">
                {awards.length}
              </span>
              badges issued
            </span>
            <span className="inline-flex items-baseline gap-1.5">
              <span className="text-2xl font-semibold tabular-nums text-ink">
                {thisWeek.length}
              </span>
              this week
            </span>
            <span className="inline-flex items-baseline gap-1.5">
              <span className="text-2xl font-semibold tabular-nums text-ink">
                {ranked.length}
              </span>
              people recognised
            </span>
          </div>
        </div>
      </header>

      {/* ── Rising value this week ────────────────────────────────────── */}
      {rising ? (
        <RisingValue
          valueKey={rising[0]}
          sample={rising[1].sample}
          count={rising[1].count}
          share={risingShare}
        />
      ) : null}

      <div className="mt-8 grid gap-6 lg:grid-cols-[1fr_320px]">
        {/* ── Award feed ──────────────────────────────────────────────── */}
        <section>
          <div className="mb-4 flex items-center gap-2">
            <h2 className="section-title">Recent recognition</h2>
            <span className="h-px flex-1 bg-line" />
          </div>

          {awards.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-line py-16 text-center">
              <AwardIcon className="mb-2 h-7 w-7 text-neutral-300" />
              <p className="text-sm font-medium text-neutral-500">No badges yet</p>
              <p className="mt-1 text-xs text-neutral-400">
                The first piece of recognition will land here.
              </p>
            </div>
          ) : (
            <ul className="space-y-3">
              {awards.map((a, i) => (
                <AwardCard key={a.id} award={a} index={i} />
              ))}
            </ul>
          )}
        </section>

        {/* ── Leaderboard with momentum ───────────────────────────────── */}
        <aside className="lg:sticky lg:top-7 lg:self-start">
          <div className="card overflow-hidden">
            <div className="flex items-center gap-2 border-b border-line bg-gradient-to-br from-brand-50 to-white px-5 py-4">
              <Trophy className="h-4 w-4 text-amber-500" />
              <h2 className="text-sm font-semibold tracking-tight">Leaderboard</h2>
              <span className="ml-auto text-[11px] font-medium uppercase tracking-wider text-neutral-400">
                org
              </span>
            </div>

            {ranked.length === 0 ? (
              <p className="px-5 py-8 text-center text-xs text-neutral-400">
                No leaders yet — be the first to recognise someone.
              </p>
            ) : (
              <ol className="divide-y divide-line/70">
                {ranked.map((row, i) => (
                  <LeaderRow key={row.userId} row={row} rank={i} topCount={topCount} />
                ))}
              </ol>
            )}
          </div>

          <p className="mt-3 px-1 text-[11px] leading-relaxed text-neutral-400">
            Counts reflect public, issued badges only. Private recognition never
            appears on the wall.
          </p>
        </aside>
      </div>
    </div>
  );
}

/* ── Rising value banner ──────────────────────────────────────────────── */
function RisingValue({
  valueKey,
  sample,
  count,
  share,
}: {
  valueKey: string;
  sample: ApiAward;
  count: number;
  share: number;
}) {
  const Icon = valueIcon(valueKey, sample.valueIcon);
  return (
    <div className="rising mt-6 flex flex-wrap items-center gap-x-6 gap-y-4 rounded-2xl border border-line bg-white px-6 py-5 shadow-card">
      <div
        className={cn(
          "rising-medallion grid h-14 w-14 shrink-0 place-items-center rounded-2xl",
          sample.valueColorClass
        )}
      >
        <Icon className="h-7 w-7" strokeWidth={2.2} />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.16em] text-emerald-600">
          <TrendingUp className="h-3.5 w-3.5" />
          Rising value this week
        </div>
        <div className="mt-0.5 text-lg font-semibold tracking-tight text-ink">
          {sample.valueLabel}
        </div>
        <p className="mt-0.5 text-sm text-neutral-500">
          <span className="font-semibold text-ink">{count}</span>{" "}
          {count === 1 ? "badge" : "badges"} this week
          {share ? <span className="text-neutral-400"> · {share}% of recent recognition</span> : null}
        </p>
      </div>
      <div className="hidden w-40 shrink-0 sm:block">
        <div className="h-2 overflow-hidden rounded-full bg-neutral-100">
          <div
            className="rising-bar h-full rounded-full bg-gradient-to-r from-emerald-400 to-emerald-500"
            style={{ width: `${Math.max(8, share)}%` }}
          />
        </div>
      </div>
    </div>
  );
}

/* ── Award card ───────────────────────────────────────────────────────── */
function AwardCard({ award, index }: { award: ApiAward; index: number }) {
  const Icon = valueIcon(award.valueKey, award.valueIcon);
  // Stagger, but cap the delay so a long wall doesn't crawl in forever.
  const delay = Math.min(index, 14) * 0.06;
  return (
    <li
      className="wall-card group relative rounded-2xl border border-line bg-white p-5 shadow-card transition-shadow hover:shadow-pop"
      style={{ animationDelay: `${delay}s` }}
    >
      <span
        className={cn(
          "wall-card-rail absolute inset-y-4 left-0 w-1 rounded-full",
          award.valueColorClass
        )}
        aria-hidden
      />
      <div className="flex items-start gap-4 pl-2">
        <div
          className={cn(
            "wall-card-medallion grid h-11 w-11 shrink-0 place-items-center rounded-xl",
            award.valueColorClass
          )}
        >
          <Icon className="h-5 w-5" strokeWidth={2.2} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-sm">
            <span className="font-semibold text-ink">{award.fromUserName}</span>
            <span className="text-neutral-400">recognised</span>
            <span className="font-semibold text-ink">{award.toUserName}</span>
          </div>
          <span className={cn("bdg mt-2", award.valueColorClass)}>
            <Icon className="h-3 w-3" strokeWidth={2.4} />
            {award.valueLabel}
          </span>
          {award.note ? (
            <p className="mt-2.5 text-[15px] leading-relaxed text-neutral-700">
              &ldquo;{award.note}&rdquo;
            </p>
          ) : null}
          {award.evidence?.quote ? (
            <p className="mt-2 border-l-2 border-line pl-3 text-[13px] italic leading-relaxed text-neutral-500">
              {award.evidence.quote}
            </p>
          ) : null}
          <div className="mt-2.5 flex items-center gap-2 text-[11px] text-neutral-400">
            <Avatar name={award.toUserName} size="sm" className="h-5 w-5 text-[9px]" />
            <span>{timeAgo(award.issuedAt ?? award.createdAt)}</span>
            {award.source !== "manual" ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-1.5 py-0.5 font-medium text-brand-600">
                <Sparkles className="h-2.5 w-2.5" />
                {award.source === "ai" ? "AI-spotted" : "via copilot"}
              </span>
            ) : null}
          </div>
        </div>
      </div>
    </li>
  );
}

/* ── Leaderboard row with per-value mini-tally ────────────────────────── */
function LeaderRow({
  row,
  rank,
  topCount,
}: {
  row: ApiLeaderboardRow;
  rank: number;
  topCount: number;
}) {
  const tally = Object.entries(row.byValue)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 4);
  const pct = Math.max(6, Math.round((row.count / topCount) * 100));
  return (
    <li
      className="leader-row flex items-center gap-3 px-4 py-3"
      style={{ animationDelay: `${Math.min(rank, 8) * 0.05}s` }}
    >
      <span
        className={cn(
          "grid h-7 w-7 shrink-0 place-items-center rounded-full bg-gradient-to-br text-[11px] font-bold tabular-nums",
          rank < 3 ? RANK_TONE[rank] : "from-neutral-100 to-neutral-200 text-neutral-500"
        )}
      >
        {rank + 1}
      </span>
      <Avatar name={row.userName} size="sm" />
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-medium text-ink">{row.userName}</div>
        <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-neutral-100">
          <div
            className="leader-bar h-full rounded-full bg-gradient-to-r from-brand-400 to-brand-600"
            style={{ width: `${pct}%` }}
          />
        </div>
        {tally.length ? (
          <div className="mt-1.5 flex flex-wrap gap-1">
            {tally.map(([key, n]) => (
              <span
                key={key}
                className="inline-flex items-center gap-0.5 rounded-full bg-neutral-100 px-1.5 py-0.5 text-[10px] font-medium tabular-nums text-neutral-500"
                title={`${key}: ${n}`}
              >
                {key.replace(/_/g, " ")} <span className="text-neutral-400">·</span> {n}
              </span>
            ))}
          </div>
        ) : null}
      </div>
      <span className="shrink-0 text-base font-semibold tabular-nums text-ink">
        {row.count}
      </span>
    </li>
  );
}

/* ── Pure-CSS motion ──────────────────────────────────────────────────── */
const wallKeyframes = `
.wall-hero {
  background:
    radial-gradient(120% 120% at 0% 0%, #eef2ff 0%, transparent 55%),
    radial-gradient(120% 120% at 100% 0%, #faeeda 0%, transparent 50%),
    linear-gradient(135deg, #ffffff 0%, #f7f7f4 100%);
  animation: wall-fade-down 0.6s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.wall-hero-orbs {
  background:
    radial-gradient(40% 60% at 85% 110%, rgba(99, 102, 241, 0.16), transparent 70%),
    radial-gradient(35% 55% at 12% 120%, rgba(16, 185, 129, 0.12), transparent 70%);
  animation: wall-drift 14s ease-in-out infinite alternate;
}
.rising { animation: wall-fade-up 0.6s cubic-bezier(0.16, 1, 0.3, 1) 0.1s both; }
.rising-medallion { animation: rising-pulse 2.6s ease-in-out infinite; }
.rising-bar { animation: bar-grow 0.9s cubic-bezier(0.16, 1, 0.3, 1) 0.35s both; transform-origin: left; }
.wall-card {
  animation: wall-card-in 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.wall-card-medallion { transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1); }
.group:hover .wall-card-medallion { transform: rotate(-6deg) scale(1.06); }
.wall-card-rail { opacity: 0.55; transition: opacity 0.25s ease; }
.group:hover .wall-card-rail { opacity: 1; }
.leader-row { animation: wall-fade-up 0.5s cubic-bezier(0.16, 1, 0.3, 1) both; }
.leader-bar, .rising-bar { animation-name: bar-grow; }
.leader-bar { animation: bar-grow 0.8s cubic-bezier(0.16, 1, 0.3, 1) 0.3s both; transform-origin: left; }

@keyframes wall-card-in {
  from { opacity: 0; transform: translateY(14px) scale(0.985); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes wall-fade-up {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: translateY(0); }
}
@keyframes wall-fade-down {
  from { opacity: 0; transform: translateY(-12px); }
  to { opacity: 1; transform: translateY(0); }
}
@keyframes bar-grow { from { transform: scaleX(0); } to { transform: scaleX(1); } }
@keyframes rising-pulse {
  0%, 100% { transform: translateY(0); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.0); }
  50% { transform: translateY(-2px); box-shadow: 0 8px 22px -8px rgba(16, 185, 129, 0.45); }
}
@keyframes wall-drift {
  from { transform: translate3d(0, 0, 0); }
  to { transform: translate3d(0, -10px, 0); }
}
@media (prefers-reduced-motion: reduce) {
  .wall-hero, .wall-hero-orbs, .rising, .rising-medallion, .rising-bar,
  .wall-card, .leader-row, .leader-bar { animation: none !important; }
  .rising-bar, .leader-bar { transform: none !important; }
}
`;
