import { KeyRound } from "lucide-react";
import { getMe, api } from "@/lib/api";
import { Card, PageHeader } from "@/components/ui";
import { IntegrationPanel } from "@/components/integration-panel";
import { AgentKeysPanel } from "@/components/agent-keys-panel";
import type { ApiIntegration } from "@/lib/types";

export const metadata = { title: "Integrations" };

export default async function IntegrationsPage() {
  await getMe();
  const rows = await api<ApiIntegration[]>("/api/integrations");
  const microsoft = rows.find((r) => r.provider === "microsoft") ?? null;

  return (
    <>
      <PageHeader title="Integrations" subtitle="Connect your tools so Pulse can read your meetings" />
      <div className="grid gap-4 lg:grid-cols-2">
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
              <div className="text-[11px] text-neutral-400">Teams meeting transcripts, calendar</div>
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
              <KeyRound className="h-5 w-5 text-neutral-500" />
            </span>
            <div>
              <div className="text-sm font-medium">Agent keys</div>
              <div className="text-[11px] text-neutral-400">Let an external agent file standups as you</div>
            </div>
          </div>
          <AgentKeysPanel />
        </Card>
      </div>
    </>
  );
}
