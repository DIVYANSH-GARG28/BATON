import { chromium, test } from "@playwright/test";

test("record BATON 2.0 demo video", async () => {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    recordVideo: { dir: "demo-video/", size: { width: 1280, height: 720 } },
  });
  const page = await context.newPage();

  // 1. Login
  await page.goto("http://localhost:5173/login");
  await page.waitForTimeout(800);
  await page.getByLabel("Work Email").fill("demo@baton.in");
  await page.getByLabel("Password").fill("DemoPassword123!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(/\/overview/);
  await page.waitForTimeout(1000);

  // 2. Register a Battery
  await page.getByRole("link", { name: "Batteries" }).click();
  await page.waitForTimeout(800);
  const serial = `BAT-KA-${Date.now().toString().slice(-4)}`;
  const qr = `QR-KA-${Date.now().toString().slice(-4)}`;
  await page.getByPlaceholder("BAT-IN-001").fill(serial);
  await page.getByPlaceholder("QR-BAT-001").fill(qr);
  await page.getByRole("button", { name: "Register Battery" }).click();
  await page.waitForTimeout(1200);

  // 3. View Battery Detail
  await page.getByRole("link", { name: serial }).click();
  await page.waitForTimeout(1200);

  // 4. Incidents & Evidence
  await page.getByRole("link", { name: "Incidents" }).click();
  await page.waitForTimeout(800);
  await page.getByLabel("Evidence File Name").fill("hub_inspection.txt");
  await page.getByLabel("Evidence Content").fill("Casing intact, terminal verified at Bengaluru Hub 1");
  await page.getByRole("button", { name: "Upload Evidence" }).click();
  await page.waitForTimeout(1200);

  // 5. Investigation & Gap Detection
  await page.getByRole("link", { name: "Investigation" }).click();
  await page.waitForTimeout(800);
  await page.getByRole("button", { name: "Run Gap Detection" }).click();
  await page.waitForTimeout(1200);

  // 6. Kiosk Mode
  await page.goto("http://localhost:5173/kiosk");
  await page.waitForTimeout(1500);

  await context.close();
  await browser.close();
});
