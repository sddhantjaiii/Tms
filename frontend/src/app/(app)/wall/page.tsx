import { api } from "@/lib/api";
import { Wall } from "@/components/recognition/wall";
import type { ApiAward, ApiLeaderboardRow } from "@/lib/types";

export const metadata = { title: "Wall" };

export default async function WallPage() {
  const [awards, leaderboard] = await Promise.all([
    api<ApiAward[]>("/api/awards?status=issued"),
    api<ApiLeaderboardRow[]>("/api/leaderboard?scope=org"),
  ]);

  // Only public issued awards belong on the wall — the backend already scopes
  // /api/awards to issued+public for any caller, but be defensive in case a
  // party (giver/recipient) sees one of their own private awards mixed in.
  const wallAwards = awards
    .filter((a) => a.status === "issued" && a.visibility === "public")
    .sort((a, b) => (b.issuedAt ?? b.createdAt).localeCompare(a.issuedAt ?? a.createdAt));

  return <Wall awards={wallAwards} leaderboard={leaderboard} />;
}
