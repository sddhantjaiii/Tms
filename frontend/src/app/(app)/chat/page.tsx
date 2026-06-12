import { getMe } from "@/lib/api";
import { PageHeader } from "@/components/ui";
import { CopilotChat } from "@/components/copilot-chat";

export const metadata = { title: "Copilot" };

export default async function ChatPage() {
  await getMe();
  return (
    <>
      <PageHeader title="Copilot" subtitle="Your private AI assistant for the team" />
      <CopilotChat />
    </>
  );
}
