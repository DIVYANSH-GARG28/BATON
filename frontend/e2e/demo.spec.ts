import { expect, test } from "@playwright/test";

test("judge demo journey: /demo -> BAT-MV-1003 story -> gap detection -> reset", async ({ page }) => {
  await page.goto("/demo");
  await expect(page.getByText("From battery tracking to custody accountability.")).toBeVisible();
  await expect(page.getByText("DEMO DATA").first()).toBeVisible();

  await page.getByRole("button", { name: /Start Guided Story: Where Did BAT-MV-1003 Go\?/i }).click();
  await page.waitForURL("**/demo/story");

  await expect(page.getByText("STEP 1 — BATTERY OVERVIEW")).toBeVisible();
  await expect(page.getByText("BAT-MV-1003").first()).toBeVisible();
  await expect(page.getByText("Connaught Place Swap Hub (CP-HUB-01)").first()).toBeVisible();
  await expect(page.getByText("Noida Sector 62 Swap Station (N62-ST-03)").first()).toBeVisible();

  await page.getByRole("button", { name: "Run Gap Detection" }).click();
  await expect(page.getByText(/Deterministic gap engine ran/i)).toBeVisible();

  const resetPromise = page.waitForResponse((res) => res.url().includes("/api/v1/demo/reset"));
  await page.getByRole("button", { name: "Reset Demo Scenario" }).click();
  const resetRes = await resetPromise;
  expect(resetRes.status()).toBe(200);
  await expect(page.getByText(/Demo scenario safely reset/i)).toBeVisible();
});
