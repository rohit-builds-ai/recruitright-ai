import { defineConfig, devices } from "@playwright/test";

// E2E tests run against a live stack: FastAPI on :8000 (demo provider) and Next.js on :3000.
// Locally: start both (see README), then `npm run test:e2e`. CI starts them before running.
// PW_CHANNEL=chrome uses an installed Chrome instead of downloading Playwright's Chromium.
const baseURL = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "desktop",
      testIgnore: /responsive\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], channel: process.env.PW_CHANNEL || undefined, viewport: { width: 1440, height: 900 } },
    },
    {
      name: "mobile",
      testMatch: /responsive\.spec\.ts/,
      use: { ...devices["Pixel 7"], channel: process.env.PW_CHANNEL || undefined },
    },
  ],
});
