import {
  pgTable,
  text,
  uuid,
  integer,
  boolean,
  timestamp,
  date,
  numeric,
  jsonb,
  uniqueIndex,
  index,
} from "drizzle-orm/pg-core";
import { relations } from "drizzle-orm";
import type { AnyPgColumn } from "drizzle-orm/pg-core";

// ---------- Users & org ----------

export const users = pgTable(
  "users",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    name: text("name").notNull(),
    email: text("email").notNull(),
    passwordHash: text("password_hash"),
    image: text("image"),
    roleTitle: text("role_title").notNull().default("Team Member"),
    managerId: uuid("manager_id").references((): AnyPgColumn => users.id, {
      onDelete: "set null",
    }),
    isAdmin: boolean("is_admin").notNull().default(false),
    active: boolean("active").notNull().default(true),
    allocationPct: integer("allocation_pct").notNull().default(100),
    projectId: uuid("project_id").references((): AnyPgColumn => projects.id, {
      onDelete: "set null",
    }),
    createdAt: timestamp("created_at").notNull().defaultNow(),
  },
  (t) => [uniqueIndex("users_email_idx").on(t.email)]
);

export const projects = pgTable("projects", {
  id: uuid("id").primaryKey().defaultRandom(),
  name: text("name").notNull().unique(),
  description: text("description"),
  status: text("status").notNull().default("Active"), // Active | Paused | Done
  ownerId: uuid("owner_id"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
});

// ---------- Monthly performance (the Excel "Monthly Performance Tracker") ----------

export const monthlyReviews = pgTable(
  "monthly_reviews",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    month: date("month").notNull(), // first day of month
    project: text("project"),
    coreTasks: text("core_tasks"),
    allocationPct: integer("allocation_pct").notNull().default(100),
    status: text("status").notNull().default("On Track"), // On Track | Delayed | At Risk | Completed | Not Started
    tasksPlanned: integer("tasks_planned").notNull().default(0),
    tasksCompleted: integer("tasks_completed").notNull().default(0),
    perfScore: numeric("perf_score", { precision: 3, scale: 1 }), // 1.0 - 5.0
    remarks: text("remarks"),
    updatedAt: timestamp("updated_at").notNull().defaultNow(),
  },
  (t) => [uniqueIndex("monthly_user_month_idx").on(t.userId, t.month)]
);

// ---------- Tasks / deliverables (the per-employee Excel tabs) ----------

export const tasks = pgTable(
  "tasks",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    projectId: uuid("project_id").references(() => projects.id, {
      onDelete: "set null",
    }),
    month: date("month").notNull(), // tracking month
    title: text("title").notNull(), // Task / Deliverable
    status: text("status").notNull().default("Not Started"), // Not Started | In Progress | Blocked | Done
    startDate: date("start_date"),
    endDate: date("end_date"),
    percentComplete: integer("percent_complete").notNull().default(0),
    weeklyUpdate: text("weekly_update"),
    blockers: text("blockers"),
    managerComments: text("manager_comments"),
    createdAt: timestamp("created_at").notNull().defaultNow(),
    updatedAt: timestamp("updated_at").notNull().defaultNow(),
  },
  (t) => [index("tasks_user_month_idx").on(t.userId, t.month)]
);

// ---------- Standups ----------

export const standups = pgTable(
  "standups",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    date: date("date").notNull(),
    kind: text("kind").notNull(), // morning | evening
    yesterday: text("yesterday"), // morning: done since last standup / evening: done today
    today: text("today"), // morning: plan for today / evening: plan for tomorrow
    blockers: text("blockers"),
    source: text("source").notNull().default("manual"), // manual | ai
    transcriptId: uuid("transcript_id"),
    createdAt: timestamp("created_at").notNull().defaultNow(),
    updatedAt: timestamp("updated_at").notNull().defaultNow(),
  },
  (t) => [uniqueIndex("standup_user_date_kind_idx").on(t.userId, t.date, t.kind)]
);

// ---------- AI: transcripts & proposals ----------

export const transcripts = pgTable("transcripts", {
  id: uuid("id").primaryKey().defaultRandom(),
  uploaderId: uuid("uploader_id").references(() => users.id, {
    onDelete: "set null",
  }),
  meetingSubject: text("meeting_subject"),
  meetingDate: date("meeting_date").notNull(),
  kind: text("kind").notNull().default("morning"), // morning | evening | other
  source: text("source").notNull().default("paste"), // teams | paste | upload
  rawText: text("raw_text").notNull(),
  summary: text("summary"),
  processedAt: timestamp("processed_at"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
});

export type ProposalPayload = {
  memberName?: string;
  // standup
  yesterday?: string;
  today?: string;
  blockers?: string;
  // task update / new task
  taskTitle?: string;
  matchedTaskId?: string;
  newStatus?: string;
  percentComplete?: number;
  update?: string;
  note?: string;
};

export const aiProposals = pgTable(
  "ai_proposals",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    transcriptId: uuid("transcript_id")
      .notNull()
      .references(() => transcripts.id, { onDelete: "cascade" }),
    userId: uuid("user_id").references(() => users.id, { onDelete: "cascade" }),
    kind: text("kind").notNull(), // standup | task_update | new_task
    payload: jsonb("payload").$type<ProposalPayload>().notNull(),
    status: text("status").notNull().default("pending"), // pending | approved | rejected
    reviewedById: uuid("reviewed_by_id"),
    reviewedAt: timestamp("reviewed_at"),
    createdAt: timestamp("created_at").notNull().defaultNow(),
  },
  (t) => [index("proposals_status_idx").on(t.status)]
);

// ---------- Audit ----------

export const auditLog = pgTable(
  "audit_log",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    actorId: uuid("actor_id"),
    actorName: text("actor_name"),
    viaAi: boolean("via_ai").notNull().default(false),
    action: text("action").notNull(), // e.g. "task.update", "standup.create", "proposal.approve"
    entity: text("entity").notNull(),
    entityId: text("entity_id"),
    detail: jsonb("detail"),
    createdAt: timestamp("created_at").notNull().defaultNow(),
  },
  (t) => [index("audit_created_idx").on(t.createdAt)]
);

// ---------- Relations ----------

export const usersRelations = relations(users, ({ one, many }) => ({
  manager: one(users, {
    fields: [users.managerId],
    references: [users.id],
    relationName: "reports",
  }),
  reports: many(users, { relationName: "reports" }),
  project: one(projects, { fields: [users.projectId], references: [projects.id] }),
  tasks: many(tasks),
  monthlyReviews: many(monthlyReviews),
  standups: many(standups),
}));

export const tasksRelations = relations(tasks, ({ one }) => ({
  user: one(users, { fields: [tasks.userId], references: [users.id] }),
  project: one(projects, { fields: [tasks.projectId], references: [projects.id] }),
}));

export const monthlyReviewsRelations = relations(monthlyReviews, ({ one }) => ({
  user: one(users, { fields: [monthlyReviews.userId], references: [users.id] }),
}));

export const standupsRelations = relations(standups, ({ one }) => ({
  user: one(users, { fields: [standups.userId], references: [users.id] }),
}));

export const aiProposalsRelations = relations(aiProposals, ({ one }) => ({
  transcript: one(transcripts, {
    fields: [aiProposals.transcriptId],
    references: [transcripts.id],
  }),
  user: one(users, { fields: [aiProposals.userId], references: [users.id] }),
}));

export const transcriptsRelations = relations(transcripts, ({ many, one }) => ({
  proposals: many(aiProposals),
  uploader: one(users, { fields: [transcripts.uploaderId], references: [users.id] }),
}));

// ---------- Types ----------

export type User = typeof users.$inferSelect;
export type Project = typeof projects.$inferSelect;
export type Task = typeof tasks.$inferSelect;
export type MonthlyReview = typeof monthlyReviews.$inferSelect;
export type Standup = typeof standups.$inferSelect;
export type Transcript = typeof transcripts.$inferSelect;
export type AiProposal = typeof aiProposals.$inferSelect;

export const MONTHLY_STATUSES = ["On Track", "Delayed", "At Risk", "Completed", "Not Started"] as const;
export const TASK_STATUSES = ["Not Started", "In Progress", "Blocked", "Done"] as const;
