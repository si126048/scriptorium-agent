// Integration smoke for a temporary project, using only a synthetic text.
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, writeFileSync, mkdtempSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
import { chromium, expect } from "@playwright/test";

const home = mkdtempSync(join(tmpdir(), "studio-smoke-"));
const library = join(home, "library");
const catalog = join(library, "00 文献总目录");
mkdirSync(catalog, { recursive: true });
const body = "桥西另有两道水痕。";
const digest = createHash("sha256").update(body).digest("hex");
writeFileSync(join(library, "reading.md"), body);
writeFileSync(join(catalog, "manifest.json"), JSON.stringify([{
  id: "local-fixture", title: "桥西札记", edition: "乙稿", author: "测试", topic: "刻痕",
  source_path: "reading.md", reading_path: "reading.md", sha256: digest, body_sha256: digest,
}]));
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
  await page.locator("summary").filter({ hasText: "未判定" }).first().click();
  await page.getByLabel("证据关系", {exact: true}).selectOption("supports");
  await page.getByLabel("主张类型", {exact: true}).selectOption("paraphrase");
  await page.getByPlaceholder("提出或记录人姓名").fill("Synthetic proposer");
  await page.getByPlaceholder("说明该段原文与主张之间的关系").fill("测试样例，字面数词一致");
  await click("提出判定");
  await page.locator("summary").filter({ hasText: "支持 · 待复核" }).click();
  await page.getByPlaceholder("独立复核人姓名").fill("Synthetic reviewer");
  await page.getByPlaceholder("复核依据及限制").fill("仅用于模拟工程检查");
  await page.getByLabel("复核结论", {exact: true}).selectOption("confirmed");
  await click("提交独立复核");
  await expect(page.getByText("已获支持 1/1")).toBeVisible();
  await close();
  await click("回查甲稿");
  await expect(page.locator("mark")).toContainText("三道刻痕");
  await click("研究讨论");
  const queue = page.locator("details.rt-disclosure").filter({ hasText: "根据下方所选证据生成计划" });
  await queue.locator("summary").first().click();
  await queue.locator(".rt-choices input").check();
  await click("根据下方所选证据生成计划 · 本地运行");
  await expect(queue).toContainText("主研 → 审稿 → 主研 → 中文写作 → 英文写作");
  await click("用建议替换下方任务并继续编辑");
  await expect(queue.getByLabel("研究角色")).toHaveCount(5);
  await expect(queue.getByLabel("意见转交").last()).toHaveValue("research");
  await click("改用主研规划任务 · 执行前需授权");
  await expect(queue.getByLabel("研究角色")).toHaveCount(1);
  await expect(queue.getByLabel("请求专家分工与补证建议")).toBeChecked();
  await queue.locator("summary").filter({ hasText: "研究记忆" }).click();
  await page.getByPlaceholder("说明结论的适用范围、争议或需要补查的原文").fill("复核水痕");
  await click("关联所选证据并保存");
  await expect(queue).toContainText("建议继续研究");
  await queue.locator("summary").filter({ hasText: "馆藏正文补证" }).click();
  await queue.getByLabel("馆藏原文片段").fill("两道");
  await click("检索馆藏正文");
  await expect(queue.locator("blockquote")).toHaveText(body);
  await click("加入该版本并摘录此段");
  await expect(queue.locator(".rt-choices input")).toHaveCount(2);
  await page.getByPlaceholder("填写处理结果或归档理由").fill("乙稿已摘录，限甲稿判断");
  await click("记录并归档");
  await expect(queue).toContainText("主张已回应，可准备写作");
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
  await page.getByPlaceholder("审查人姓名").fill("Synthetic approval");
  for (const area of ["文献", "方法", "论证", "语言"]) {
    await page.locator("select[name=area]").selectOption({ label: area });
    await page.getByPlaceholder("核对依据、范围与结论").fill("离线模拟，仅工程验证");
    await click("记录通过");
    await expect(page.getByText(area + " · Synthetic approval", {exact: true})).toBeVisible();
  }
  await click("批准本地定稿");
  await click("批准定稿");
  await expect(page.getByRole("button", { name: "批准本地定稿" })).toBeDisabled();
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
  await click("研究讨论");
  await expect(page.locator(".rt-dialog")).toContainText("乙稿已摘录，限甲稿判断");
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
