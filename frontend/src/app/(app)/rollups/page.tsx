import { redirect } from "next/navigation";
import { Layers } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { dateLabel, todayKey } from "@/lib/utils";
import { Card, PageHeader } from "@/components/ui";
import { RollupPanel } from "@/components/rollup-panel";
import type { ApiRollup } from "@/lib/types";

export const metadata = { title: "Rollups" };

export default async function RollupsPage({
  searchParams,
}: {
  searchParams: Promise<{ date?: string }>;
}) {
  const me = await getMe();
  if (!me.isManager) redirect("/");

  const sp = await searchParams;
  const date = /^\d{4}-\d{2}-\d{2}$/.test(sp.date ?? "") ? sp.date! : todayKey();

  const rollups = await api<ApiRollup[]>(`/api/rollups?date=${date}`);

  return (
    <>
      <PageHeader
        title="Standup rollups"
        subtitle="Generate an AI summary of your team's day from their standups, review the draft, then approve it — nothing is shared until you sign off."
      />

      <Card className="card-pad">
        <h3 className="section-title mb-4 flex items-center gap-2">
          <Layers className="h-4 w-4 text-brand-600" /> {dateLabel(date)}
        </h3>
        <RollupPanel date={date} rollups={rollups} />
      </Card>
    </>
  );
}
