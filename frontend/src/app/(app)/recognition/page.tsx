import { Award } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { Card, PageHeader } from "@/components/ui";
import type { ApiUser, ApiValue, ApiAward, ApiLeaderboardRow } from "@/lib/types";
import { AwardForm } from "@/components/recognition/award-form";
import { AwardFeed } from "@/components/recognition/award-feed";
import { Leaderboard } from "@/components/recognition/leaderboard";
import { MyApprovals } from "@/components/recognition/my-approvals";

export const metadata = { title: "Recognition" };

export default async function RecognitionPage() {
  const me = await getMe();

  const [allUsers, values, awards, leaderboard] = await Promise.all([
    api<ApiUser[]>("/api/users"),
    api<ApiValue[]>("/api/values"),
    api<ApiAward[]>("/api/awards"),
    api<ApiLeaderboardRow[]>("/api/leaderboard?scope=org"),
  ]);
  const pending = me.isManager
    ? await api<ApiAward[]>("/api/awards/pending")
    : [];

  const members = allUsers.filter((u) => u.active);

  return (
    <>
      <PageHeader
        title="Recognition"
        subtitle="Celebrate teammates living the company values — badges, shout-outs and a friendly leaderboard."
      />

      <div className="grid gap-4 lg:grid-cols-5">
        <div className="space-y-4 lg:col-span-3">
          <Card className="card-pad">
            <h3 className="section-title mb-4 flex items-center gap-2">
              <Award className="h-4 w-4 text-brand-600" /> Give a badge
            </h3>
            <AwardForm members={members} values={values} meId={me.user.id} />
          </Card>

          {me.isManager ? (
            <Card className="card-pad">
              <h3 className="section-title mb-4">
                Pending my approval {pending.length ? `(${pending.length})` : ""}
              </h3>
              <MyApprovals pending={pending} />
            </Card>
          ) : null}

          <Card className="card-pad">
            <h3 className="section-title mb-4">Recent recognition</h3>
            <AwardFeed awards={awards} />
          </Card>
        </div>

        <div className="lg:col-span-2">
          <Card className="card-pad">
            <h3 className="section-title mb-4">Leaderboard</h3>
            <Leaderboard rows={leaderboard} values={values} />
          </Card>
        </div>
      </div>
    </>
  );
}
