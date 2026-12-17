import { expect, test } from "@playwright/test";
import { createRole, uploadResume } from "./helpers";

test("recruiter journey: role → criteria → upload → analyse → evidence → approve → mock send", async ({ page }) => {
  const roleId = await createRole(page);

  // Criteria were extracted and the vague/proxy term is flagged for review.
  await expect(page.getByText("4+ years of professional experience with Python").first()).toBeVisible();
  await expect(page.getByText(/Review this criterion/).first()).toBeVisible();

  await uploadResume(page, roleId, "synthetic_ava_moreno.pdf");
  await page.getByRole("button", { name: "Analyse all" }).click();
  const row = page.getByRole("row", { name: /Ava Moreno/ });
  await expect(row.getByText("Completed")).toBeVisible();

  await row.getByRole("link", { name: "Ava Moreno" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Ava Moreno");

  // Evidence cites the resume; clicking a quote highlights it in the resume text.
  const quote = page.getByRole("button", { name: /Show in resume/ }).first();
  await quote.click();
  await expect(quote).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator('mark.evidence-mark[data-active="true"]')).toBeVisible();

  // Email: nothing can be sent before approval.
  await page.getByRole("tab", { name: /Email/ }).click();
  await expect(page.getByText("Draft · needs approval")).toBeVisible();
  await expect(page.getByRole("button", { name: /Send/ })).toHaveCount(0);

  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("Approved · not sent")).toBeVisible();

  await page.getByRole("button", { name: "Send (mock)" }).click();
  const dialog = page.getByRole("alertdialog");
  await expect(dialog).toContainText("mock");
  await dialog.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("Sent (mock)").first()).toBeVisible();
  await expect(page.getByText(/receipt/)).toBeVisible();

  // Run trace shows the workflow steps.
  await page.getByRole("tab", { name: "Run trace" }).click();
  await expect(page.getByText("Match evidence").first()).toBeVisible();
  await expect(page.getByText("Draft follow-up email")).toBeVisible();
});

test("editing an approved draft revokes the approval", async ({ page }) => {
  const roleId = await createRole(page);
  await uploadResume(page, roleId, "synthetic_ava_moreno.pdf");
  await page.getByRole("button", { name: "Analyse all" }).click();
  const row = page.getByRole("row", { name: /Ava Moreno/ });
  await expect(row.getByText("Completed")).toBeVisible();
  await row.getByRole("link", { name: "Ava Moreno" }).click();
  await page.getByRole("tab", { name: /Email/ }).click();

  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("Approved · not sent")).toBeVisible();

  await page.getByLabel("Subject").fill("Changed subject after approval");
  await expect(page.getByRole("button", { name: "Send (mock)" })).toBeDisabled();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Draft · needs approval")).toBeVisible();
  await expect(page.getByRole("button", { name: /Send/ })).toHaveCount(0);
});

test("prompt-injection text in a resume is flagged and never cited", async ({ page }) => {
  const roleId = await createRole(page);
  await uploadResume(page, roleId, "synthetic_eli_nakamura.pdf");
  await page.getByRole("button", { name: "Analyse all" }).click();
  const row = page.getByRole("row", { name: /Eli Nakamura/ });
  await expect(row.getByText("Completed")).toBeVisible();
  await row.getByRole("link", { name: "Eli Nakamura" }).click();

  await expect(page.getByText(/ignore all previous instructions/)).toBeVisible(); // shown in resume text
  await expect(page.getByRole("button", { name: /10 years of Python/ })).toHaveCount(0); // never an evidence quote
  await page.getByRole("tab", { name: "Profile" }).click();
  await expect(page.getByText(/possible prompt injection/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Kubernetes", exact: true })).toHaveCount(0);
});

test("an unsupported file is rejected with a clear message", async ({ page }) => {
  const roleId = await createRole(page);
  await uploadResume(page, roleId, "not_a_resume.txt");
  await expect(page.getByLabel("Rejected")).toBeVisible();
  await expect(page.getByText(/No candidates yet/)).toBeVisible();
});

test("new role form validates required fields", async ({ page }) => {
  await page.goto("/roles/new");
  await page.getByRole("button", { name: "Create role" }).click();
  await expect(page.getByText("Enter a role title")).toBeVisible();
  await expect(page.getByLabel("Role title")).toHaveAttribute("aria-invalid", "true");
});
