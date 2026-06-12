import { test, expect } from "@playwright/test";

const EMAIL = process.env.E2E_EMAIL ?? "siddhant.jaiswal@klypup.com";
const PASSWORD = process.env.E2E_PASSWORD ?? "ChangeMe123!";

test("login → dashboard → pages → logout", async ({ page }) => {
  await page.goto("/login");
  await page.fill('input[name="email"]', EMAIL);
  await page.fill('input[name="password"]', PASSWORD);
  await page.click("button:has-text('Sign in')");
  await expect(page.getByText(/Good (morning|afternoon|evening)/)).toBeVisible({ timeout: 15000 });

  await page.goto("/standups");
  await expect(page).toHaveURL(/standups/);
  await page.goto("/tracker");
  await expect(page).toHaveURL(/tracker/);

  // logout via the sidebar button (title="Sign out")
  await page.click('button[title="Sign out"]');
  await expect(page).toHaveURL(/login/, { timeout: 10000 });
});

test("unauthenticated user is redirected to login", async ({ page }) => {
  await page.context().clearCookies();
  await page.goto("/tracker");
  await expect(page).toHaveURL(/login/);
});
