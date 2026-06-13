import { revalidatePath } from "next/cache";
import { Bell, Check, KeyRound, Mail, MessageSquare, Minus, Send, Slack } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { Card, PageHeader } from "@/components/ui";
import { IntegrationPanel } from "@/components/integration-panel";
import { AgentKeysPanel } from "@/components/agent-keys-panel";
import { testNotify } from "@/app/insights-actions";
import type { ApiIntegration, ApiNotifyStatus } from "@/lib/types";

export const metadata = { title: "Integrations" };

async function sendTestNotification() {
  "use server";
  await testNotify();
  revalidatePath("/integrations");
}

const NOTIFY_CHANNELS: { key: keyof ApiNotifyStatus; label: string; hint: string; Icon: typeof Mail }[] = [
  { key: "email", label: "Email", hint: "SMTP — daily briefs & test sends", Icon: Mail },
  { key: "teams", label: "Microsoft Teams", hint: "Incoming webhook — recognition posts", Icon: MessageSquare },
  { key: "slack", label: "Slack", hint: "Incoming webhook — recognition posts", Icon: Slack },
];

export default async function IntegrationsPage() {
  const me = await getMe();
  const rows = await api<ApiIntegration[]>("/api/integrations");
  const microsoft = rows.find((r) => r.provider === "microsoft") ?? null;

  const notify = await api<ApiNotifyStatus>("/api/notify/status").catch(
    () => ({ email: false, teams: false, slack: false } satisfies ApiNotifyStatus),
  );
  const anyConfigured = notify.email || notify.teams || notify.slack;

  return (
    <>
      <PageHeader title="Integrations" subtitle="Connect your tools so Pulse can read your meetings" />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        {/* Column A — Microsoft 365 + Notifications stacked */}
        <div className="space-y-4">
          <Card className="card-pad">
            <div className="mb-2 flex items-center gap-2">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-neutral-100">
                <svg viewBox="0 0 21 21" className="h-5 w-5" aria-hidden>
                  <rect x="1" y="1" width="9" height="9" fill="#f25022" />
                  <rect x="11" y="1" width="9" height="9" fill="#7fba00" />
                  <rect x="1" y="11" width="9" height="9" fill="#00a4ef" />
                  <rect x="11" y="11" width="9" height="9" fill="#ffb900" />
                </svg>
              </span>
              <div>
                <div className="text-sm font-medium">Microsoft 365</div>
                <div className="text-[11px] text-neutral-500">Teams meeting transcripts, calendar</div>
              </div>
            </div>
            <p className="mb-3 text-xs leading-relaxed text-neutral-500">
              Connecting lets Pulse fetch transcripts for meetings you attend (transcription must be ON).
              SharePoint and email connectors are coming next.
            </p>
            <IntegrationPanel microsoft={microsoft} />
          </Card>

          <Card className="card-pad">
            <div className="mb-2 flex items-center gap-2">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-neutral-100">
                <Bell className="h-5 w-5 text-neutral-500" />
              </span>
              <div>
                <div className="text-sm font-medium">Notifications</div>
                <div className="text-[11px] text-neutral-500">Push briefs &amp; recognition to email, Teams &amp; Slack</div>
              </div>
            </div>
            <p className="mb-3 text-xs leading-relaxed text-neutral-500">
              Configured via server environment. Each channel is a no-op until its credentials are set — nothing
              is sent until you switch it on.
            </p>
            <ul className="divide-y divide-line/60 rounded-lg border border-line">
              {NOTIFY_CHANNELS.map(({ key, label, hint, Icon }) => {
                const on = notify[key];
                return (
                  <li key={key} className="flex items-center gap-3 px-3 py-2.5">
                    <Icon className="h-4 w-4 shrink-0 text-neutral-500" />
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium">{label}</div>
                      <div className="text-[11px] text-neutral-500">{hint}</div>
                    </div>
                    {on ? (
                      <span className="badge inline-flex items-center gap-1 border border-emerald-200 bg-emerald-50 text-emerald-700">
                        <Check className="h-3 w-3" /> Configured
                      </span>
                    ) : (
                      <span className="badge inline-flex items-center gap-1 bg-neutral-100 text-neutral-500">
                        <Minus className="h-3 w-3" /> Not configured
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
            {me.user.isAdmin ? (
              <form action={sendTestNotification} className="mt-3 flex items-center gap-2">
                <button className="btn-ghost" disabled={!anyConfigured}>
                  <Send className="h-4 w-4" /> Send test
                </button>
                <span className="text-[11px] text-neutral-500">
                  {anyConfigured
                    ? `Sends a test to your configured channel(s)${notify.email ? ` (email → ${me.user.email})` : ""}.`
                    : "Configure a channel above to enable a test send."}
                </span>
              </form>
            ) : null}
          </Card>
        </div>

        {/* Column B — Agent keys */}
        <div className="space-y-4">
          <Card className="card-pad">
            <div className="mb-2 flex items-center gap-2">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-neutral-100">
                <KeyRound className="h-5 w-5 text-neutral-500" />
              </span>
              <div>
                <div className="text-sm font-medium">Agent keys</div>
                <div className="text-[11px] text-neutral-500">Let an external agent file standups as you</div>
              </div>
            </div>
            <AgentKeysPanel />
          </Card>
        </div>
      </div>
    </>
  );
}
