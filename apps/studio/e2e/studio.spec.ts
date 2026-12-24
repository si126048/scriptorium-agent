import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const SCREENSHOT_DIR = path.resolve("screenshots");

test.beforeAll(() => {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
});

test("first-round research workbench flow and screenshots (1440×900)", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");

  // 1. Initial load verification
  await expect(
    page.getByRole("heading", { name: "桥东札记校读" })
  ).toBeVisible();
  await expect(page.getByTestId("mode-badge")).toHaveText("模拟数据");
  await expect(page.getByTestId("run-phase-badge")).toHaveText("已暂停");
  await expect(page.getByTestId("spent-label")).toHaveText("费用未知");
  await expect(page.getByTestId("budget-label")).toHaveText("¥1.00");
  await expect(page.getByTestId("file-page-src-a")).toContainText("第 3 页");
  await expect(page.getByTestId("file-page-src-b")).toContainText("第 4 页");
  await expect(page.getByTestId("printed-page-src-a")).toContainText("未核定");
  await expect(page.getByTestId("printed-page-src-b")).toContainText("未核定");

  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, "desktop-1440x900-initial.png"),
    fullPage: false,
  });

  // 2. Evidence lookup with exact Unicode code-point highlights
  await page.getByTestId("locate-evidence-ev-a").click();
  await expect(page.getByTestId("evidence-match-text-ev-a")).toHaveText(
    "三道刻痕"
  );
  await expect(page.getByTestId("evidence-highlight-ev-a")).toContainText(
    "引文命中 · 甲稿"
  );

  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, "desktop-1440x900-evidence-highlight.png"),
    fullPage: false,
  });

  await page.getByTestId("locate-evidence-ev-b").click();
  await expect(page.getByTestId("evidence-match-text-ev-b")).toHaveText(
    "两道刻痕"
  );
  await expect(page.getByTestId("evidence-highlight-ev-b")).toContainText(
    "引文命中 · 乙稿"
  );

  // 3. Single / Compare mode switch
  await page.getByTestId("mode-single-btn").click();
  await expect(page.getByTestId("source-column-src-b")).toBeVisible();
  await expect(page.getByTestId("source-column-src-a")).toHaveCount(0);
  await page.getByTestId("edition-pill-src-a").click();
  await expect(page.getByTestId("source-column-src-a")).toBeVisible();
  await page.getByTestId("mode-compare-btn").click();
  await expect(page.getByTestId("source-column-src-a")).toBeVisible();
  await expect(page.getByTestId("source-column-src-b")).toBeVisible();

  // 4. Simulate B revision -> stale B evidence & claim, A still locatable
  await page.getByTestId("demo-controls-trigger").click();
  await page.getByTestId("demo-revise-b-btn").click();
  await expect(page.getByTestId("claim-status-c1")).toHaveText("需复核");
  await expect(page.getByTestId("evidence-status-ev-b")).toContainText(
    "需复核"
  );
  await expect(page.getByTestId("source-stale-alert-src-b")).toBeVisible();
  await expect(page.getByTestId("locate-evidence-ev-b")).toBeDisabled();
  await expect(page.getByTestId("locate-evidence-ev-a")).toBeEnabled();
  await page.getByTestId("locate-evidence-ev-a").click();
  await expect(page.getByTestId("evidence-match-text-ev-a")).toHaveText(
    "三道刻痕"
  );

  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, "desktop-1440x900-revised-stale.png"),
    fullPage: false,
  });

  // Reset demo
  await page.getByTestId("demo-controls-trigger").click();
  await page.getByTestId("demo-reset-btn").click();
  await expect(page.getByTestId("claim-status-c1")).toHaveText("待人工核对");
  await expect(page.getByTestId("locate-evidence-ev-b")).toBeEnabled();

  // 5. Resume -> Pause advances revision 2 -> 3 -> 4 and appends exactly 2 events
  await page.getByTestId("run-command-btn").click();
  await expect(page.getByTestId("run-phase-badge")).toHaveText("运行中");
  await expect(page.getByTestId("run-revision")).toContainText("v3");

  await page.getByTestId("run-command-btn").click();
  await expect(page.getByTestId("run-phase-badge")).toHaveText("已暂停");
  await expect(page.getByTestId("run-revision")).toContainText("v4");

  await page.getByTestId("toggle-events-btn").click();
  await expect(page.getByTestId("events-panel").locator("li")).toHaveCount(4);

  // 6. Disconnected port displays explicit failure & recovery
  await page.getByTestId("demo-controls-trigger").click();
  await page.getByTestId("demo-toggle-offline-btn").click();
  await expect(page.getByTestId("offline-screen")).toBeVisible();
  await page.getByTestId("reconnect-demo-port-btn").click();
  await expect(
    page.getByRole("heading", { name: "桥东札记校读" })
  ).toBeVisible();
});

test("compact desktop layout (1024×768) and narrow window keyboard access", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await page.goto("/");

  await expect(
    page.getByRole("heading", { name: "桥东札记校读" })
  ).toBeVisible();
  await page.getByTestId("locate-evidence-ev-a").click();
  await expect(page.getByTestId("evidence-match-text-ev-a")).toHaveText(
    "三道刻痕"
  );

  // Verify no horizontal overflow at 1024×768
  const overflow1024 = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(overflow1024).toBe(false);

  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, "compact-1024x768.png"),
    fullPage: false,
  });

  // Narrow viewport switches to accessible tab bar
  await page.setViewportSize({ width: 760, height: 800 });
  const claimsTab = page.getByRole("tab", { name: /主张与异议/ });
  await expect(claimsTab).toBeVisible();
  await claimsTab.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("locate-evidence-ev-b")).toBeVisible();
  await page.getByTestId("locate-evidence-ev-b").click();
  await expect(page.getByTestId("evidence-match-text-ev-b")).toHaveText(
    "两道刻痕"
  );
});
