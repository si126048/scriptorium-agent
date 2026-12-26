// Exercise the offline case in an empty workspace. An optional bundled host path
// selects the packaged runtime instead of the source checkout.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, mkdirSync, rmSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
import { chromium, expect } from "@playwright/test";

const root = fileURLToPath(new URL("../../", import.meta.url));
const home = mkdtempSync(join(tmpdir(), "scriptorium-demo-"));
const lib = join(home, "library");
mkdirSync(lib);
const bundle = process.argv[2] && resolve(process.argv[2]);
const ext = process.platform === "win32" ? ".exe" : "";
const executable = bundle ? join(bundle, "host", "scriptorium-host" + ext) : "python";
const args = bundle
  ? ["--binary", join(bundle, "bin", "scriptorium-cli" + ext), "--dist", join(bundle, "studio-dist")]
  : ["-m", "apps.host.server"];
const env = { PATH: process.env.PATH, SystemRoot: process.env.SystemRoot, PYTHONUTF8: "1" };
const launch = async () => {
  const child = spawn(executable, [...args, "--home", home, "--library", lib, "--port", "0", "--no-browser"],
    { cwd: root, env, stdio: ["ignore", "pipe", "inherit"] });
  const [line] = await once(child.stdout, "data", { signal: AbortSignal.timeout(30000) });
  return { child, url: line.toString().trim().split(" ").at(-1) };
};
let server, browser;
async function stop() {
  if (server?.child.exitCode === null) {
    const exited = once(server.child, "exit");
    server.child.kill();
    await exited;
  }
}
try {
  server = await launch();
  const candidate = join(process.env.LOCALAPPDATA || "", "ms-playwright/chromium-1243/chrome-win64/chrome.exe");
  browser = await chromium.launch({ executablePath: existsSync(candidate) ? candidate : undefined });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.setDefaultTimeout(12000);
  page.on("pageerror", err => console.error(err.message));
  page.on("response", async response => {
    if (!response.ok()) console.error(response.status(), (await response.text()).slice(0, 180));
  });
  await page.route("**/*", route => route.request().url().startsWith(server.url) ? route.continue() : route.abort());
  const click = name => page.getByRole("button", { name, exact: true }).click();
  await page.goto(server.url);
  await click("快速导览");
  for (const [name, phrase] of [
    ["1845 年德文手稿", "oder Selbstveränderung"],
    ["1888 年德文刊本", "umwälzende Praxis"],
    ["2007 年英译本", "or self-changing"],
  ]) {
    await click("回查" + name);
    await expect(page.locator(".evidence-highlight")).toContainText(phrase);
    await click("《提纲》导览");
  }
  await page.getByLabel("试用反馈").fill("已核对第三条");
  await click("保存本地反馈");
  await expect(page.getByText("已保存到当前项目。")).toBeVisible({ timeout: 15000 });
  await click("编辑并导出中英文待审稿");
  const editor = page.locator(".rt-paper");
  const revised = (await editor.inputValue()) + "\n\n复核记录";
  await editor.fill(revised);
  await click("保存文稿");
  await expect(editor).toHaveAttribute("data-unsaved", "false");
  await stop();
  server = await launch();
  await page.goto(server.url);
  await page.locator(".project-line").first().click();
  await click("文稿与出版");
  await expect(editor).toHaveValue(revised);
  for (const lang of ["中文", "English"]) {
    await click(lang);
    for (const format of ["MD", "DOCX"]) {
      const pending = page.waitForEvent("download");
      await click(format);
      const bytes = readFileSync(await (await pending).path());
      if (format === "DOCX") expect(bytes.subarray(0, 2).toString()).toBe("PK");
      else expect(bytes.toString()).toContain(lang === "中文" ? "未审草稿" : "DRAFT");
    }
  }
  await click("关闭面板");
  await click("《提纲》导览");
  await expect(page.getByLabel("试用反馈")).toHaveValue("已核对第三条");
  console.log("DEMO_OK: 3 witnesses, saved feedback, restart, 4 draft exports");
} catch (error) {
  console.error(String(error).slice(0, 850), error.stack?.split("\n").filter(line => line.includes("demo-smoke")).slice(-1));
  process.exitCode = 1;
} finally {
  await browser?.close();
  await stop();
  rmSync(home, { recursive: true, force: true });
}
