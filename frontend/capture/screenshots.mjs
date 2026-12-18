// Takes the README screenshots (docs/screenshots/) from the real running app with synthetic data.
// Precondition: a freshly reset stack with demo data loaded and analysed, e.g.
//   docker compose down -v && docker compose up -d   then POST /api/demo/seed and POST /api/roles/{id}/runs
// Run from frontend/: node capture/screenshots.mjs ../docs/screenshots
import { chromium } from "@playwright/test";

const out = process.argv[2] ?? "../docs/screenshots";
const base = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";
const api = (p, init) => fetch(base + p, { headers: { "content-type": "application/json" }, ...init });

const roles = await (await api("/api/roles")).json();
const backend = roles.find((r) => r.title.includes("Backend"));
const cands = await (await api(`/api/roles/${backend.id}/candidates`)).json();
const byName = (n) => cands.find((c) => c.display_name?.startsWith(n));
const [ava, ben, eli] = [byName("Ava"), byName("Ben"), byName("Eli")];

// Recruiter actions, so the pipeline shows stages a person set (the workflow never changes stages).
await api(`/api/candidates/${ava.id}`, { method: "PATCH", body: JSON.stringify({ stage: "interview" }) });
await api(`/api/candidates/${ben.id}`, { method: "PATCH", body: JSON.stringify({ stage: "reviewing" }) });
const avaDetail = await (await api(`/api/candidates/${ava.id}`)).json();
const draft = avaDetail.drafts.find((d) => d.status === "draft");
if (draft) {
  await api(`/api/drafts/${draft.id}/approve`, {
    method: "POST",
    body: JSON.stringify({ expected_hash: draft.content_hash }),
  });
}

const browser = await chromium.launch({ channel: process.env.PW_CHANNEL ?? "chrome" });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));

async function shot(name, path, before) {
  await page.goto(base + path, { waitUntil: "networkidle" });
  await page.getByRole("heading", { level: 1 }).waitFor();
  if (before) await before();
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${out}/${name}.png` });
}

await shot("01-dashboard", "/");
await shot("02-role-candidates", `/roles/${backend.id}`);
await shot("03-criteria", `/roles/${backend.id}?tab=criteria`);
await shot("04-evidence", `/candidates/${ben.id}`, async () => {
  await page.getByRole("button", { name: /Show in resume/ }).nth(1).click();
});
await shot("05-injection-flagged", `/candidates/${eli.id}?tab=profile`);
await shot("06-questions", `/candidates/${ben.id}?tab=questions`);
await shot("07-approval-gate", `/candidates/${ava.id}?tab=email`);
await shot("08-run-trace", `/candidates/${ben.id}?tab=trace`, async () => {
  await page.getByText("Inputs and outputs").nth(1).click();
});
await shot("09-settings", "/settings");

const mobile = await browser.newPage({ viewport: { width: 375, height: 800 } });
await mobile.goto(`${base}/candidates/${ben.id}`, { waitUntil: "networkidle" });
await mobile.waitForTimeout(600);
await mobile.screenshot({ path: `${out}/10-mobile.png` });
const overflow = await mobile.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);

console.log("mobile horizontal overflow:", overflow);
console.log("page errors:", errors.length ? errors : "none");
await browser.close();
