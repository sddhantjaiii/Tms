import { test, expect, Page } from "@playwright/test";

// Phase 6A/6B component coverage: OKRs/goals, mood pulse, planned-vs-actual
// hours, agent keys, AI review-draft button, notification settings.

const EMAIL = process.env.E2E_EMAIL ?? "siddhant.jaiswal@klypup.com";
const PASSWORD = process.env.E2E_PASSWORD ?? "ChangeMe123!";

async function login(page: Page) {
  await page.goto("/login");
  await page.fill('input[name="email"]', EMAIL);
  await page.fill('input[name="password"]', PASSWORD);
  await page.click("button:has-text('Sign in')");
  await expect(page).toHaveURL(/\/$/, { timeout: 15000 });
  await expect(page.getByText(/Sign out|Dashboard|Recognition/i).first()).toBeVisible({ timeout: 15000 });
}

test.describe.configure({ mode: "parallel" });

test("nav: Goals link present (6A)", async ({ page }) => {
  await login(page);
  await expect(page.getByRole("link", { name: /Goals/i }).first()).toBeVisible();
});

test("goals page: OKRs header + add-goal form (6A)", async ({ page }) => {
  await login(page);
  await page.goto("/goals");
  await expect(page.locator("main")).toContainText(/Goals & OKRs/i);
  await expect(page.getByRole("button", { name: /Add goal/i }).first()).toBeVisible();
  // a target-date input on the create form
  await expect(page.locator('input[name="targetDate"]').first()).toBeVisible();
});

test("standups: mood picker renders 5 faces (6A)", async ({ page }) => {
  await login(page);
  await page.goto("/standups");
  const moodGroup = page.getByRole("group", { name: /Mood/i }).first();
  await expect(moodGroup).toBeVisible();
  // five 1-5 mood buttons, each labelled
  for (const label of ["Rough", "Low", "Okay", "Good", "Great"]) {
    await expect(moodGroup.getByRole("button", { name: label })).toBeVisible();
  }
});

test("standups: a mood face toggles pressed (6A)", async ({ page }) => {
  await login(page);
  await page.goto("/standups");
  const good = page.getByRole("group", { name: /Mood/i }).first().getByRole("button", { name: "Good" });
  await good.click();
  await expect(good).toHaveAttribute("aria-pressed", "true");
});

test("tasks: planned-vs-actual hours inputs (6A)", async ({ page }) => {
  await login(page);
  await page.goto("/tasks");
  // current month has seeded tasks → rows render estimate/actual hour inputs
  await expect(page.locator('input[name="estimateHours"]').first()).toBeVisible();
  await expect(page.locator('input[name="actualHours"]').first()).toBeVisible();
});

test("integrations: agent keys + notifications cards (6A/6B)", async ({ page }) => {
  await login(page);
  await page.goto("/integrations");
  await expect(page.locator("main")).toContainText(/Agent keys/i);
  await expect(page.locator("main")).toContainText(/Notifications/i);
  // the three notify channels + admin test control
  await expect(page.locator("main")).toContainText(/Email/i);
  await expect(page.locator("main")).toContainText(/Teams/i);
  await expect(page.locator("main")).toContainText(/Slack/i);
  await expect(page.getByRole("button", { name: /Send test/i }).first()).toBeVisible();
});

test("member page: AI review-draft button for a manager (6B)", async ({ page }) => {
  await login(page);
  await page.goto("/team");
  await page.getByRole("link", { name: /Shivam|Saket|Paras|Aditya/i }).first().click();
  await expect(page).toHaveURL(/\/team\//);
  // manager-only affordance inside the monthly-review form
  await expect(page.getByRole("button", { name: /Draft with AI/i }).first()).toBeVisible();
});

test("notify status endpoint returns booleans only, no secrets (6B)", async ({ page }) => {
  await login(page);
  const res = await page.request.get("/api/notify/status");
  expect(res.ok()).toBeTruthy();
  const body = await res.json();
  expect(typeof body.email).toBe("boolean");
  expect(typeof body.teams).toBe("boolean");
  expect(typeof body.slack).toBe("boolean");
  // never leak configured secrets
  const raw = JSON.stringify(body).toLowerCase();
  expect(raw).not.toContain("smtp");
  expect(raw).not.toContain("webhook");
  expect(raw).not.toContain("password");
});
