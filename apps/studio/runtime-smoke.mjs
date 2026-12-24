// Integration smoke for a temporary project, using only a synthetic text.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
import { chromium, expect } from "@playwright/test";

const home = mkdtempSync(join(tmpdir(), "studio-smoke-"));
const root = fileURLToPath(new URL("../../", import.meta.url));
const server = spawn(
  process.env.PYTHON || "python",
  [
    "-m",
    "apps.host.server",
    "--no-browser",
    "--port",
    "0",
    "--home",
    home,
    "--library",
    join(home, "library"),
  ],
  { cwd: root, stdio: ["ignore", "pipe", "inherit"] },
);
let browser;
try {
  const url = await new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(Error("startup timeout")), 15000);
    server.once("exit", () => {
      clearTimeout(t);
      reject(Error("startup failed"));
    });
    server.stdout.once("data", (chunk) => {
      clearTimeout(t);
      resolve(chunk.toString().trim().split(" ").at(-1));
    });
  });
  const executablePath = [
    process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    join(
      process.env.LOCALAPPDATA || "",
      "ms-playwright/chromium-1243/chrome-win64/chrome.exe",
    ),
  ].find((p) => p && existsSync(p));
  browser = await chromium.launch({ executablePath });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
  });
  page.setDefaultTimeout(8000);
  page.on("pageerror", (e) => console.error(e.message));
  page.on("response", async (r) => {
    if (!r.ok()) console.error(r.status(), await r.text());
  });
  const click = async (name) =>
    page.getByRole("button", { name, exact: true }).click();
  const close = () => click("关闭面板");
  await page.goto(url);
  await click("新建项目");
  await page.locator("[name=title]").fill("桥东札记");
  await page.locator("[name=question]").fill("水位和刻痕如何相互印证？");
  await click("创建并打开");
  await expect(page.getByTestId("mode-badge")).toHaveText("运行时连接");
  await click("暂停");
  await click("继续");
  await click("项目与馆藏");
  await page
    .locator("[name=file]")
    .setInputFiles({
      name: "桥东.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("🌿 桥下有三道刻痕。"),
    });
  await page.locator("[name=edition]").fill("甲稿");
  await click("导入");
  await expect(page.getByRole("status")).toContainText("已保存");
  await close();
  await page.locator(".manuscript-text").evaluate((el) => {
    const range = document.createRange();
    range.setStart(el.firstChild, 6);
    range.setEnd(el.firstChild, 10);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  });
  await page.getByRole("button", { name: /摘录 4 字/ }).click();
  await expect(page.locator("blockquote")).toHaveText("三道刻痕");
  await page.getByPlaceholder("写下可被反驳的判断").fill("刻痕共有三道。");
  await page.locator(".rt-choices input").check();
  await click("保存主张");
  await page.locator("[name=objection]").fill("刻痕可能有缺失。");
  await page.locator("[name=reply]").fill("仅就甲稿所载而言。");
  await click("记录异议与回应");
  await expect(page.locator(".rt-item").last()).toContainText("已回应");
  await close();
  await click("回查甲稿");
  await expect(page.locator("mark")).toContainText("三道刻痕");
  await click("研究讨论");
  await click("运行本地对读");
  await expect(page.locator(".rt-dialog")).toContainText("本轮问题");
  await close();
  await click("文稿与出版");
  for (const lang of ["中文", "English"]) {
    await click(lang);
    await page.locator(".rt-paper").fill(lang + " · draft");
    await page.getByRole("button", { name: /甲稿 · 行/ }).click();
    await click("保存文稿");
    await expect(page.getByRole("button", { name: "保存文稿" })).toBeDisabled();
  }
  for (const kind of ["DOCX", "MD", "私有档案 ZIP", "证据图 SVG"]) {
    const [file] = await Promise.all([
      page.waitForEvent("download"),
      click(kind),
    ]);
    if (await file.failure()) throw Error("download failed");
  }
  await close();
  await page.reload();
  await page.locator(".project-line").first().click();
  await expect(page.getByTestId("claim-objection")).toContainText("缺失");
  console.log(
    "Studio local workspace: create, pause, resume, import, quote, claim, discussion, drafts, exports and reopen OK",
  );
} finally {
  await browser?.close();
  if (server.exitCode === null) {
    const done = once(server, "exit");
    server.kill();
    await done;
  }
  rmSync(home, { recursive: true, force: true, maxRetries: 4 });
}
