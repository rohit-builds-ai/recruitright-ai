import { expect, test } from "@playwright/test";

// Follows the 60-second capture plan in docs/DEMO_SCRIPT.md. All data is synthetic.
const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));

test.beforeAll(async ({ request }) => {
  // Setup happens outside the recorded page: load the demo data and analyse every candidate.
  expect((await request.post("/api/demo/seed")).ok()).toBeTruthy();
  const roles = await (await request.get("/api/roles")).json();
  for (const r of roles) expect((await request.post(`/api/roles/${r.id}/runs`)).ok()).toBeTruthy();
  // Wait until every run has finished so the dashboard shows a settled state.
  await expect
    .poll(
      async () => {
        const runs: { status: string }[] = await (await request.get("/api/runs")).json();
        return runs.filter((x) => x.status === "queued" || x.status === "running").length;
      },
      { timeout: 120_000, intervals: [1000] },
    )
    .toBe(0);
});

test("demo", async ({ page }) => {
  // 0–8 s: dashboard
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await pause(6000);

  // 8–18 s: role → criteria, with the review flag on vague/proxy wording
  await page.getByRole("link", { name: "Roles" }).first().click();
  await page.getByRole("link", { name: /Senior Backend/ }).first().click();
  await page.getByRole("tab", { name: /Criteria/ }).click();
  const flag = page.getByText(/Review this criterion/).first();
  await expect(flag).toBeVisible();
  await flag.scrollIntoViewIfNeeded();
  await pause(7000);

  // 18–35 s: Ben → evidence; click a quote to highlight it in the resume
  await page.getByRole("tab", { name: "Candidates" }).click();
  await page.getByRole("link", { name: /Ben / }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Ben");
  await pause(4000);
  const quotes = page.getByRole("button", { name: /Show in resume/ });
  await quotes.first().click();
  await pause(4500);
  if ((await quotes.count()) > 2) {
    await quotes.nth(2).click();
    await pause(4500);
  }

  // 35–42 s: Eli → profile shows the prompt-injection warning
  await page.goBack();
  await page.getByRole("link", { name: /Eli / }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Eli");
  await page.getByRole("tab", { name: "Profile" }).click();
  await expect(page.getByText(/possible prompt injection/).first()).toBeVisible();
  await pause(4000);
  await page.getByText(/ignore all previous instructions/).first().scrollIntoViewIfNeeded();
  await pause(3000);

  // 42–55 s: approval gate on Ava's email
  await page.goBack();
  await page.getByRole("link", { name: /Ava / }).first().click();
  await page.getByRole("tab", { name: /Email/ }).click();
  await expect(page.getByText("Draft · needs approval").first()).toBeVisible();
  await pause(1500);
  await page.getByRole("button", { name: "Approve" }).first().click();
  await expect(page.getByText("Approved · not sent").first()).toBeVisible();
  await pause(1500);
  const subject = page.getByLabel("Subject").first();
  await subject.click();
  await subject.press("End");
  await subject.pressSequentially(" (updated)", { delay: 80 });
  await page.getByRole("button", { name: "Save changes" }).first().click();
  await expect(page.getByText("Draft · needs approval").first()).toBeVisible();
  await pause(2000);
  await page.getByRole("button", { name: "Approve" }).first().click();
  await page.getByRole("button", { name: "Send (mock)" }).first().click();
  await pause(1200);
  await page.getByRole("alertdialog").getByRole("button", { name: "Send" }).click();
  await expect(page.getByText(/receipt/).first()).toBeVisible();
  await pause(2500);

  // 55–60 s: run trace
  await page.getByRole("tab", { name: "Run trace" }).click();
  await expect(page.getByText("Match evidence").first()).toBeVisible();
  await pause(5000);
});
