import { getMe, api } from "@/lib/api";
import { Card, PageHeader } from "@/components/ui";
import type { ApiUser, ApiProject, ApiValue, ApiFeedback, ApiFeedbackRequest } from "@/lib/types";
import { FeedbackForm } from "@/components/feedback/feedback-form";
import { FeedbackInbox } from "@/components/feedback/feedback-inbox";
import { RequestList } from "@/components/feedback/request-list";

export const metadata = { title: "Feedback" };

export default async function FeedbackPage() {
  const me = await getMe();

  const [allUsers, projects, values, received, given, incoming] = await Promise.all([
    api<ApiUser[]>("/api/users"),
    api<ApiProject[]>("/api/projects"),
    api<ApiValue[]>("/api/values?active=true"),
    api<ApiFeedback[]>("/api/feedback?box=received"),
    api<ApiFeedback[]>("/api/feedback?box=given"),
    api<ApiFeedbackRequest[]>("/api/feedback/requests?box=incoming"),
  ]);

  const members = allUsers.filter((u) => u.active && u.id !== me.user.id);
  const activeValues = values.filter((v) => v.active);

  return (
    <>
      <PageHeader
        title="Feedback"
        subtitle="Give typed feedback, rate against the company values, and answer your open request cycles."
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-4">
          <Card className="card-pad">
            <h3 className="section-title mb-3">Give feedback</h3>
            <FeedbackForm members={members} projects={projects} values={activeValues} />
          </Card>

          <Card className="card-pad">
            <FeedbackInbox received={received} given={given} />
          </Card>
        </div>

        <div className="space-y-4">
          <Card className="card-pad">
            <RequestList incoming={incoming} members={members} />
          </Card>
        </div>
      </div>
    </>
  );
}
