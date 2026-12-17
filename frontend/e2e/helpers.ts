import path from "node:path";
import { expect, type Page } from "@playwright/test";

export const FIXTURES = path.join(__dirname, "fixtures");

// Synthetic job description (fictional company), same shape as the demo dataset.
export const BACKEND_JD = `Senior Backend Engineer - Northwind Labs (fictional company)

Requirements
- 4+ years of professional experience with Python
- Experience with PostgreSQL or MySQL
- Docker and Kubernetes in production
- Experience designing REST APIs
- Bachelor's degree in Computer Science or equivalent experience

Nice to have
- Experience with Kafka
- AWS experience
- Excellent communication skills`;

/** Create a fresh role through the UI and return its id. */
export async function createRole(page: Page, title = `E2E Backend ${Date.now()}`): Promise<string> {
  await page.goto("/roles/new");
  await page.getByLabel("Role title").fill(title);
  await page.getByLabel("Job description").fill(BACKEND_JD);
  await page.getByRole("button", { name: "Create role" }).click();
  await expect(page).toHaveURL(/\/roles\/[a-f0-9]{32}\?tab=criteria/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText(title);
  return page.url().match(/roles\/([a-f0-9]{32})/)![1];
}

export async function uploadResume(page: Page, roleId: string, file: string) {
  await page.goto(`/roles/${roleId}`);
  await page.locator('input[type="file"]').setInputFiles(path.join(FIXTURES, file));
  await expect(page.getByRole("status").filter({ hasText: file })).toBeVisible();
}
