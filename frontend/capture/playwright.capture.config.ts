import { defineConfig } from "@playwright/test";

// Records the 60-second demo (docs/DEMO_SCRIPT.md) from the real running app.
// Not part of the test suite. Run: npx playwright test --config capture/playwright.capture.config.ts
export default defineConfig({
  testDir: ".",
  testMatch: "demo.capture.ts",
  outputDir: "../test-results/capture",
  timeout: 180_000,
  workers: 1,
  reporter: "line",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000",
    channel: process.env.PW_CHANNEL,
    viewport: { width: 1440, height: 900 },
    video: { mode: "on", size: { width: 1440, height: 900 } },
    colorScheme: "light",
  },
});
