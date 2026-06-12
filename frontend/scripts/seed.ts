/**
 * Seeds Neon with the data from IT_Team_Performance_Tracker_With_Employee_Tabs.xlsx
 * (June 2026 reporting period) plus a starter org chart.
 *
 * Run:  npm run db:push && npm run db:seed
 *
 * NOTE: emails are guessed from the firstname[.lastname]@klypup.com pattern.
 * Fix any that don't match real Microsoft 365 addresses in Admin → Users,
 * otherwise sign-in won't link to the right person.
 */
import "dotenv/config";
import { neon } from "@neondatabase/serverless";
import { drizzle } from "drizzle-orm/neon-http";
import bcrypt from "bcryptjs";
import * as schema from "../src/db/schema";

const sql = neon(process.env.DATABASE_URL!);
const db = drizzle(sql, { schema });

const MONTH = "2026-06-01";

const PROJECTS = [
  { name: "Infrastructure / Cloud", description: "Cloud architecture, CI/CD, environments" },
  { name: "AI Platform Development", description: "ML pipeline, model training, evaluation" },
  { name: "Web Applications", description: "Customer-facing web apps" },
  { name: "Core Platform", description: "Backend APIs and platform features" },
  { name: "Testing & Automation", description: "QA, regression, automation" },
  { name: "Operations", description: "Sprint coordination, resource mapping" },
];

type SeedMember = {
  name: string;
  email: string;
  roleTitle: string;
  project: string;
  coreTasks: string;
  status: string;
  planned: number;
  completed: number;
  score: string;
  remarks: string;
  isAdmin?: boolean;
  manager?: string; // name of manager
  tasks: { title: string; status: string; pct: number; update?: string; blockers?: string }[];
};

const MEMBERS: SeedMember[] = [
  {
    name: "Siddhant Jaiswal",
    email: "siddhant.jaiswal@klypup.com",
    roleTitle: "AI Engineer",
    project: "AI Platform Development",
    coreTasks: "Core ML pipeline, architecture deployment",
    status: "On Track",
    planned: 14,
    completed: 13,
    score: "4.6",
    remarks: "Solid delivery on core model training",
    isAdmin: true,
    tasks: [
      { title: "Core ML pipeline v2", status: "In Progress", pct: 80, update: "Training loop stable, eval harness wired in" },
      { title: "Model architecture deployment", status: "In Progress", pct: 70 },
    ],
  },
  {
    name: "Shivam Shrivastava",
    email: "shivam.shrivastava@klypup.com",
    roleTitle: "Sr. DevOps Engineer",
    project: "Infrastructure / Cloud",
    coreTasks: "CI/CD automation, cloud architecture management",
    status: "On Track",
    planned: 12,
    completed: 12,
    score: "4.8",
    remarks: "None - Pipeline migration completed successfully",
    manager: "Siddhant Jaiswal",
    tasks: [
      { title: "CI/CD pipeline migration", status: "Done", pct: 100, update: "Migration completed successfully" },
      { title: "Cloud architecture management", status: "In Progress", pct: 60 },
    ],
  },
  {
    name: "Saket Thakur",
    email: "saket.thakur@klypup.com",
    roleTitle: "AI Intern",
    project: "AI Platform Development",
    coreTasks: "Model evaluation, prompt engineering, fine-tuning scripts",
    status: "On Track",
    planned: 8,
    completed: 7,
    score: "4.2",
    remarks: "Learning curve handling smoothly",
    manager: "Siddhant Jaiswal",
    tasks: [
      { title: "Model evaluation suite", status: "In Progress", pct: 75 },
      { title: "Fine-tuning scripts", status: "In Progress", pct: 50, update: "Baseline runs complete" },
    ],
  },
  {
    name: "Paras Asanani",
    email: "paras.asanani@klypup.com",
    roleTitle: "Fullstack Intern",
    project: "Web Applications",
    coreTasks: "Frontend UI components, API integrations",
    status: "Delayed",
    planned: 10,
    completed: 7,
    score: "3.5",
    remarks: "Blocker: Waiting on final backend API definitions",
    manager: "Siddhant Jaiswal",
    tasks: [
      { title: "Frontend UI components", status: "In Progress", pct: 65 },
      { title: "API integrations", status: "Blocked", pct: 30, blockers: "Waiting on final backend API definitions" },
    ],
  },
  {
    name: "Akanksha",
    email: "akanksha@klypup.com",
    roleTitle: "Software Engineer",
    project: "Core Platform",
    coreTasks: "Backend API developments & feature updates",
    status: "On Track",
    planned: 10,
    completed: 10,
    score: "4.5",
    remarks: "None",
    manager: "Siddhant Jaiswal",
    tasks: [
      { title: "Backend API development", status: "In Progress", pct: 85 },
      { title: "Feature updates", status: "Done", pct: 100 },
    ],
  },
  {
    name: "Aditya",
    email: "aditya@klypup.com",
    roleTitle: "QA Engineer",
    project: "Testing & Automation",
    coreTasks: "Regression testing & bug tracking",
    status: "On Track",
    planned: 12,
    completed: 11,
    score: "4.2",
    remarks: "None",
    manager: "Siddhant Jaiswal",
    tasks: [
      { title: "Regression test suite", status: "In Progress", pct: 90 },
      { title: "Bug triage & tracking", status: "In Progress", pct: 80 },
    ],
  },
  {
    name: "Nandini",
    email: "nandini@klypup.com",
    roleTitle: "Management Intern",
    project: "Operations",
    coreTasks: "Sprint coordination & team resource mapping",
    status: "On Track",
    planned: 8,
    completed: 8,
    score: "4.4",
    remarks: "None",
    manager: "Siddhant Jaiswal",
    tasks: [
      { title: "Sprint coordination", status: "In Progress", pct: 88 },
      { title: "Team resource mapping", status: "Done", pct: 100 },
    ],
  },
];

async function main() {
  console.log("Seeding projects…");
  const projectRows = await db
    .insert(schema.projects)
    .values(PROJECTS)
    .onConflictDoNothing()
    .returning();
  const allProjects = projectRows.length
    ? projectRows
    : await db.select().from(schema.projects);
  const projectByName = new Map(allProjects.map((p) => [p.name, p.id]));

  console.log("Seeding users…");
  const adminPassword = process.env.SEED_ADMIN_PASSWORD || "ChangeMe123!";
  const adminHash = await bcrypt.hash(adminPassword, 10);
  const userIdByName = new Map<string, string>();
  for (const m of MEMBERS) {
    const [u] = await db
      .insert(schema.users)
      .values({
        name: m.name,
        email: m.email.toLowerCase(),
        passwordHash: m.isAdmin ? adminHash : null,
        roleTitle: m.roleTitle,
        isAdmin: !!m.isAdmin,
        projectId: projectByName.get(m.project),
        allocationPct: 100,
      })
      .onConflictDoNothing()
      .returning();
    if (u) userIdByName.set(m.name, u.id);
  }
  if (userIdByName.size === 0) {
    console.log("Users already exist — skipping the rest. Truncate tables to re-seed.");
    return;
  }

  console.log("Linking managers…");
  for (const m of MEMBERS) {
    if (!m.manager) continue;
    const { eq } = await import("drizzle-orm");
    await db
      .update(schema.users)
      .set({ managerId: userIdByName.get(m.manager) })
      .where(eq(schema.users.id, userIdByName.get(m.name)!));
  }

  console.log("Seeding June 2026 monthly reviews…");
  await db.insert(schema.monthlyReviews).values(
    MEMBERS.map((m) => ({
      userId: userIdByName.get(m.name)!,
      month: MONTH,
      project: m.project,
      coreTasks: m.coreTasks,
      allocationPct: 100,
      status: m.status,
      tasksPlanned: m.planned,
      tasksCompleted: m.completed,
      perfScore: m.score,
      remarks: m.remarks,
    }))
  );

  console.log("Seeding tasks…");
  await db.insert(schema.tasks).values(
    MEMBERS.flatMap((m) =>
      m.tasks.map((t) => ({
        userId: userIdByName.get(m.name)!,
        projectId: projectByName.get(m.project),
        month: MONTH,
        title: t.title,
        status: t.status,
        percentComplete: t.pct,
        weeklyUpdate: t.update,
        blockers: t.blockers,
        startDate: "2026-06-01",
      }))
    )
  );

  console.log("");
  console.log("Done. Sign in as siddhant.jaiswal@klypup.com");
  console.log(`Password: ${adminPassword}  ← CHANGE THIS after first login (your profile page)`);
  console.log("Then set teammates' passwords + fix any guessed emails in Admin → Users.");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
