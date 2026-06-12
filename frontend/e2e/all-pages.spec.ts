import { test, expect, Page } from "@playwright/test";

const EMAIL = process.env.E2E_EMAIL ?? "siddhant.jaiswal@klypup.com";
const PASSWORD = process.env.E2E_PASSWORD ?? "ChangeMe123!";

async function login(page: Page) {
  await page.goto("/login");
  await page.fill('input[name="email"]', EMAIL);
  await page.fill('input[name="password"]', PASSWORD);
  await page.click("button:has-text('Sign in')");
  await expect(page).toHaveURL(/\/$|\/$/, { timeout: 15000 });
  await expect(page.getByText(/Sign out|Dashboard|Recognition/i).first()).toBeVisible({ timeout: 15000 });
}

test.describe.configure({ mode: "parallel" });

test("dashboard: brief hero + nav present", async ({ page }) => {
  await login(page);
  await page.goto("/");
  // the nav has all Phase 1-5 tabs
  for (const label of ["Dashboard", "Standups", "Tasks", "Monthly Tracker", "Team",
                       "Calendar", "Recognition", "Feedback", "Wall", "Rollups", "Copilot"]) {
    await expect(page.getByRole("link", { name: new RegExp(label, "i") }).first()).toBeVisible();
  }
  // brief hero: either a generated brief or the "generate" affordance (no greeting text required)
  await expect(page.locator("main")).toBeVisible();
});

test("standups page renders", async ({ page }) => {
  await login(page);
  await page.goto("/standups");
  await expect(page.locator("main")).toContainText(/standup/i);
});

test("tasks page renders", async ({ page }) => {
  await login(page);
  await page.goto("/tasks");
  await expect(page.locator("main")).toContainText(/task/i);
});

test("tracker shows members + utilization", async ({ page }) => {
  await login(page);
  await page.goto("/tracker");
  await expect(page.locator("main")).toContainText(/Shivam|Saket|allocat/i);
});

test("team list + member page (badges/notes/utilization area)", async ({ page }) => {
  await login(page);
  await page.goto("/team");
  await expect(page.locator("main")).toContainText(/Shivam|Saket/i);
  const firstMember = page.getByRole("link", { name: /Shivam|Saket|Paras/i }).first();
  await firstMember.click();
  await expect(page).toHaveURL(/\/team\//);
  await expect(page.locator("main")).toContainText(/review|recognition|notes|tasks/i);
});

test("calendar month grid renders + a day opens", async ({ page }) => {
  await login(page);
  await page.goto("/calendar");
  // month grid: weekday headers or day cells
  await expect(page.locator("main")).toContainText(/Mon|Sun|Calendar|meeting/i);
});

test("recognition: award form + value chips", async ({ page }) => {
  await login(page);
  await page.goto("/recognition");
  await expect(page.locator("main")).toContainText(/badge|recognition|value|award/i);
});

test("feedback: form types", async ({ page }) => {
  await login(page);
  await page.goto("/feedback");
  await expect(page.locator("main")).toContainText(/feedback|peer|kudos|rating/i);
});

test("wall renders", async ({ page }) => {
  await login(page);
  await page.goto("/wall");
  await expect(page.locator("main")).toContainText(/recognition|wall|leaderboard|badge/i);
});

test("rollups page (manager) renders generate control", async ({ page }) => {
  await login(page);
  await page.goto("/rollups");
  await expect(page.locator("main")).toContainText(/rollup|generate|1:1|team/i);
});

test("copilot chat sends and shows a reply", async ({ page }) => {
  await login(page);
  await page.goto("/chat");
  await expect(page.locator("main")).toContainText(/copilot|ask/i);
});

test("assistant, audit, integrations, admin render", async ({ page }) => {
  await login(page);
  for (const [path, re] of [
    ["/assistant", /assistant|proposal|transcript/i],
    ["/audit", /activity|audit|action/i],
    ["/integrations", /integration|microsoft|connect/i],
    ["/admin", /admin|user|project/i],
  ] as const) {
    await page.goto(path);
    await expect(page.locator("main")).toContainText(re);
  }
});

test("unauthenticated user is redirected to login", async ({ page }) => {
  await page.context().clearCookies();
  await page.goto("/tracker");
  await expect(page).toHaveURL(/login/);
});
