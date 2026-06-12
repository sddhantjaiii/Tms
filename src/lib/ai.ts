import { bedrock } from "@ai-sdk/amazon-bedrock";
import { generateObject, generateText } from "ai";
import { z } from "zod";

/**
 * All AI goes through AWS Bedrock (Claude). Configure ONE of:
 *   AWS_BEARER_TOKEN_BEDROCK (Bedrock API key — simplest), or
 *   AWS_ACCESS_KEY_ID + AWS_SECRET_ACCESS_KEY (IAM, SigV4)
 * plus AWS_REGION and BEDROCK_MODEL_ID (e.g.
 *   "global.anthropic.claude-sonnet-4-5-20250929-v1:0").
 */
function model() {
  return bedrock(
    process.env.BEDROCK_MODEL_ID ?? "global.anthropic.claude-sonnet-4-5-20250929-v1:0"
  );
}

export const standupExtractionSchema = z.object({
  summary: z
    .string()
    .describe("2-3 sentence neutral summary of the standup meeting"),
  entries: z
    .array(
      z.object({
        memberName: z.string().describe("Speaker's name exactly as best identified"),
        yesterday: z
          .string()
          .describe("What they completed / did (empty string if not mentioned)"),
        today: z
          .string()
          .describe("What they plan to do next (empty string if not mentioned)"),
        blockers: z
          .string()
          .describe("Blockers or dependencies mentioned (empty string if none)"),
      })
    )
    .describe("One entry per team member who spoke"),
  taskUpdates: z
    .array(
      z.object({
        memberName: z.string(),
        taskTitle: z
          .string()
          .describe("The existing task this update refers to, matched from the provided task list when possible"),
        newStatus: z
          .enum(["Not Started", "In Progress", "Blocked", "Done"])
          .optional()
          .describe("Only when the transcript clearly implies a status change"),
        percentComplete: z
          .number()
          .min(0)
          .max(100)
          .optional()
          .describe("Only when an explicit completion level was stated or strongly implied"),
        update: z.string().describe("One-line progress note for the task"),
        blockers: z.string().optional(),
      })
    )
    .describe("Updates that map to existing tasks. Be conservative — only clear, explicit updates."),
  newTasks: z
    .array(
      z.object({
        memberName: z.string(),
        taskTitle: z.string().describe("Title for the newly mentioned piece of work"),
        note: z.string().optional(),
      })
    )
    .describe("Work items mentioned that do NOT match any existing task"),
});

export type StandupExtraction = z.infer<typeof standupExtractionSchema>;

export async function extractFromTranscript(opts: {
  raw: string;
  kind: string; // morning | evening | other
  memberNames: string[];
  existingTasks: { member: string; title: string }[];
}): Promise<StandupExtraction> {
  const { object } = await generateObject({
    model: model(),
    schema: standupExtractionSchema,
    system: `You extract structured standup data from meeting transcripts for an IT team.
Rules:
- Map speakers to these team members (fuzzy-match nicknames/diarization labels): ${opts.memberNames.join(", ")}.
- If a speaker can't be confidently mapped to a listed member, still include them with your best-guess name.
- This is a ${opts.kind} standup. For "morning": yesterday = work done since last standup, today = plan for today. For "evening": yesterday = what got done today, today = plan for tomorrow.
- Existing tasks per member (use EXACT titles when an update refers to one):
${opts.existingTasks.map((t) => `  - ${t.member}: ${t.title}`).join("\n") || "  (none)"}
- Be conservative with status changes and percentages. Never invent work that wasn't said.
- Keep every field concise (max ~2 sentences).`,
    prompt: `Transcript:\n\n${opts.raw.slice(0, 60000)}`,
  });
  return object;
}

export async function generateDigest(context: string): Promise<string> {
  const { text } = await generateText({
    model: model(),
    system:
      "You write crisp weekly team digests for an engineering manager. Plain text with short sections: Highlights, Risks & Blockers, People watch-outs, Suggested actions. No fluff, no markdown headers bigger than a line. Max ~250 words.",
    prompt: context,
  });
  return text;
}
