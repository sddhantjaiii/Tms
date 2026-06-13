import { Award, Sparkles } from "lucide-react";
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

      <div className="grid items-start gap-4 lg:grid-cols-5">
        <div className="space-y-4 lg:col-span-3">
          <Card className="overflow-hidden">
            <div className="relative overflow-hidden border-b border-line bg-gradient-to-r from-brand-50 to-white px-5 py-4">
              <div className="flex items-center gap-2.5">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-white/70 text-brand-600 shadow-card backdrop-blur">
                  <Award className="h-4 w-4" strokeWidth={2.2} />
                </span>
                <div className="min-w-0">
                  <h3 className="flex items-center gap-1.5 text-sm font-semibold tracking-tight text-ink">
                    Give a badge
                    <Sparkles className="h-3.5 w-3.5 text-brand-500" />
                  </h3>
                  <p className="text-[11px] leading-tight text-neutral-500">
                    Recognize a teammate living the company values.
                  </p>
                </div>
              </div>
            </div>
            <div className="card-pad">
              <AwardForm members={members} values={values} meId={me.user.id} />
            </div>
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

        <div className="lg:col-span-2 lg:sticky lg:top-7 lg:self-start">
          <Card className="card-pad">
            <h3 className="section-title mb-4">Leaderboard</h3>
            <Leaderboard rows={leaderboard} values={values} />
          </Card>
        </div>
      </div>
    </>
  );
}
