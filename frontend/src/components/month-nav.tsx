import Link from "next/link";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { monthLabel, shiftMonth } from "@/lib/utils";

export function MonthNav({
  month,
  basePath,
  extra = "",
}: {
  month: string;
  basePath: string;
  extra?: string;
}) {
  return (
    <div className="flex items-center gap-1 rounded-lg border border-line bg-white p-0.5">
      <Link href={`${basePath}?month=${shiftMonth(month, -1)}${extra}`} className="rounded-md p-1.5 hover:bg-neutral-100">
        <ChevronLeft className="h-4 w-4" />
      </Link>
      <span className="min-w-32 px-1 text-center text-sm font-medium">{monthLabel(month)}</span>
      <Link href={`${basePath}?month=${shiftMonth(month, 1)}${extra}`} className="rounded-md p-1.5 hover:bg-neutral-100">
        <ChevronRight className="h-4 w-4" />
      </Link>
    </div>
  );
}
