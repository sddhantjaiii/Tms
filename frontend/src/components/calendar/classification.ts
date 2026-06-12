// Shared classification visual language for the calendar.
// Meeting classifications: standup | one_on_one | leadership | project | other.

export const CLASS_LABEL: Record<string, string> = {
  standup: "Standup",
  one_on_one: "1:1",
  leadership: "Leadership",
  project: "Project",
  other: "Other",
};

/** Order used to legend + stable rendering. */
export const CLASS_ORDER = ["standup", "one_on_one", "leadership", "project", "other"] as const;

type ClassStyle = { chip: string; dot: string; bar: string };

const STYLES: Record<string, ClassStyle> = {
  standup: { chip: "bg-sky-50 text-sky-700 border border-sky-200", dot: "bg-sky-500", bar: "bg-sky-400" },
  one_on_one: { chip: "bg-violet-50 text-violet-700 border border-violet-200", dot: "bg-violet-500", bar: "bg-violet-400" },
  leadership: { chip: "bg-amber-50 text-amber-700 border border-amber-200", dot: "bg-amber-500", bar: "bg-amber-400" },
  project: { chip: "bg-emerald-50 text-emerald-700 border border-emerald-200", dot: "bg-emerald-500", bar: "bg-emerald-400" },
  other: { chip: "bg-neutral-100 text-neutral-600 border border-neutral-200", dot: "bg-neutral-400", bar: "bg-neutral-300" },
};

const FALLBACK: ClassStyle = STYLES.other;

function style(cls: string | null | undefined): ClassStyle {
  return (cls && STYLES[cls]) || FALLBACK;
}

/** Tailwind classes for a small chip / badge that names the classification. */
export function classChipClass(cls: string | null | undefined): string {
  return style(cls).chip;
}

/** A solid dot color for legends and inline markers. */
export function classDotClass(cls: string | null | undefined): string {
  return style(cls).dot;
}

/** A bar/accent color (slightly lighter) used on day-cell chips. */
export function classBarClass(cls: string | null | undefined): string {
  return style(cls).bar;
}

export function classLabel(cls: string | null | undefined): string {
  return (cls && CLASS_LABEL[cls]) || (cls ?? "Other");
}
