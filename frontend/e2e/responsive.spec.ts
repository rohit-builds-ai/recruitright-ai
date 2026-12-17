import { expect, test } from "@playwright/test";

test.beforeAll(async ({ request }) => {
  await request.post("/api/demo/seed");
});

test("core screens have no horizontal overflow on a phone and the menu opens", async ({ page, request }) => {
  const roles = await (await request.get("/api/roles")).json();
  const role = roles.find((r: { is_synthetic: boolean }) => r.is_synthetic);
  const cands = await (await request.get(`/api/roles/${role.id}/candidates`)).json();
  for (const path of ["/", "/roles", `/roles/${role.id}`, `/candidates/${cands[0].id}`, "/approvals"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, `horizontal overflow on ${path}`).toBeLessThanOrEqual(1);
  }
  await page.getByRole("button", { name: "Open navigation" }).click();
  await expect(page.getByRole("dialog").getByRole("link", { name: "Approvals" })).toBeVisible();
});
