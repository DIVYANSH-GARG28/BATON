import { expect, test } from "@playwright/test";
import { execSync } from "node:child_process";

const EMAIL = `e2e-${Date.now()}@baton.in`;
const PASSWORD = "E2ePassword123!";

test.beforeAll(() => {
  execSync(`..\\backend\\.venv\\Scripts\\python.exe ..\\backend\\tests\\e2e_seed.py`, {
    cwd: process.cwd(),
    env: { ...process.env, E2E_EMAIL: EMAIL, E2E_PASSWORD: PASSWORD },
    stdio: "inherit",
  });
});

test("real browser-to-backend E2E: login, battery registry, incident+evidence, investigation, kiosk, logout", async ({
  page,
}) => {
  // 1. Login
  await page.goto("/login");
  await page.getByLabel("Work Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/overview/);
  await expect(page.getByText("Operations Overview")).toBeVisible();

  // 2. Register Battery
  await page.getByRole("link", { name: "Batteries" }).click();
  await expect(page).toHaveURL(/\/batteries/);
  const serial = `SN-E2E-${Date.now()}`;
  const qr = `QR-E2E-${Date.now()}`;
  await page.getByPlaceholder("BAT-IN-001").fill(serial);
  await page.getByPlaceholder("QR-BAT-001").fill(qr);
  await page.getByRole("button", { name: "Register Battery" }).click();
  await expect(page.getByText(serial)).toBeVisible();

  // 3. Battery Detail
  await page.getByRole("link", { name: serial }).click();
  await expect(page.getByText("Current Recorded Custody")).toBeVisible();

  // 4. Incidents & Evidence Upload
  await page.getByRole("link", { name: "Incidents" }).click();
  await page.getByLabel("Evidence File Name").fill("e2e_note.txt");
  await page.getByLabel("Evidence Content").fill("E2E inspection observation");
  await page.getByRole("button", { name: "Upload Evidence" }).click();
  await expect(page.getByText(/Uploaded e2e_note\.txt/)).toBeVisible();

  // 5. Investigation & Gap Detection
  await page.getByRole("link", { name: "Investigation" }).click();
  await page.getByRole("button", { name: "Run Gap Detection" }).click();
  await expect(page.getByText("Custody Gap & AI Investigation")).toBeVisible();

  // 6. Kiosk & Mobile Viewport
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/kiosk");
  await expect(page.getByText("BATON KIOSK")).toBeVisible();
  await expect(page.getByText("Start Battery Handover")).toBeVisible();

  // 7. Logout
  await page.getByRole("button", { name: "End Session" }).click();
  await expect(page).toHaveURL(/\/login/);
});
