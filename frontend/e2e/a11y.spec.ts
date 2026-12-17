import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Automated WCAG 2.1 A/AA checks with axe-core. Automated checks find a subset of issues;
// they do not replace a manual keyboard and screen-reader review.
const PAGES = ["/", "/roles", "/roles/new", "/approvals", "/activity", "/settings"];

test.beforeAll(async ({ request }) => {
  await request.post("/api/demo/seed");
});

for (const path of PAGES) {
  test(`no serious or critical axe violations on ${path}`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
  });
}

test("no serious or critical axe violations on a candidate page", async ({ page, request }) => {
  const roles = await (await request.get("/api/roles")).json();
  const role = roles.find((r: { is_synthetic: boolean }) => r.is_synthetic);
  const cands = await (await request.get(`/api/roles/${role.id}/candidates`)).json();
  await page.goto(`/candidates/${cands[0].id}`);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.waitForLoadState("networkidle");
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
});

test("primary navigation works with the keyboard", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Roles" }).focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/roles$/);
});

// QA-002: the Content-Security-Policy must not block anything the app itself needs.
test("core pages load with the CSP header and no CSP violations", async ({ page, request }) => {
  const violations: string[] = [];
  page.on("console", (m) => {
    if (/Content Security Policy|Refused to/i.test(m.text())) violations.push(m.text());
  });
  const roles = await (await request.get("/api/roles")).json();
  const role = roles.find((r: { is_synthetic: boolean }) => r.is_synthetic);
  const cands = await (await request.get(`/api/roles/${role.id}/candidates`)).json();
  for (const path of [...PAGES, `/roles/${role.id}`, `/candidates/${cands[0].id}`]) {
    const res = await page.goto(path);
    expect(res?.headers()["content-security-policy"]).toContain("frame-ancestors 'none'");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
  }
  expect(violations).toEqual([]);
});
