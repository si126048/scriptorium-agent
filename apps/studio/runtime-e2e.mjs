// Full runtime E2E for Scriptorium 4.0:
// Flow A: chapterPlan -> ResearchDiscussion -> stepPreview/step/decide -> chapterSave(queue) -> revise/review -> assemble
// Flow B: SupportAssessment -> self-review block -> counter-evidence -> response -> 4-review -> formal export +/- -> history restore
// Uses ONLY isolated temp dir, synthetic texts, and an ephemeral loopback mock LLM server (127.0.0.1).
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
import { chromium, expect } from "@playwright/test";

const root = fileURLToPath(new URL("../../", import.meta.url));
const home = mkdtempSync(join(tmpdir(), "studio-runtime-e2e-"));
const library = join(home, "library");

function startMockLlm() {
  let reqCounter = 0;
  const server = createServer((req, res) => {
    const chunks = [];
    req.on("data", (c) => chunks.push(c));
    req.on("end", () => {
      reqCounter += 1;
      const body = JSON.parse(Buffer.concat(chunks).toString("utf-8"));
      const content = body.messages?.[0]?.content ?? "";
      const ids = [...new Set(Array.from(content.matchAll(/\[\[([a-f0-9]{16})\]\]/g), (m) => m[1]))];
      const cite = ids.map((id) => `[[${id}]]`).join(" ");
      let answer = `[SYNTHETIC MOCK ${reqCounter}] Close reading excerpt noted. ${cite}`;
      if (content.includes("仅写指定章节正文")) {
        answer = `甲稿所载刻痕需结合版本范围加以限定。${cite}`;
      } else if (content.includes("Write only this chapter in English")) {
        answer = `This synthetic English witness paragraph limits the claim to the cited passage. ${cite}`;
      } else if (content.includes("独立审查本章")) {
        answer = `建议限定版本适用范围并核对反证。${cite}`;
      } else if (content.includes("仅研究本章问题")) {
        answer = `研读记录：当前引文仅覆盖甲本字面，建议留意另一处记载。${cite}`;
      }

      if (body.stream) {
        res.writeHead(200, {
          "Content-Type": "text/event-stream; charset=utf-8",
          "X-Request-Id": `e2e-mock-${reqCounter}`,
        });
        const mid = Math.floor(answer.length / 2);
        res.write(`data: ${JSON.stringify({ choices: [{ delta: { content: answer.slice(0, mid) } }] })}\n\n`);
        res.write(`data: ${JSON.stringify({ choices: [{ delta: { content: answer.slice(mid) } }] })}\n\n`);
        res.write(`data: ${JSON.stringify({ choices: [{ delta: {}, finish_reason: "stop" }] })}\n\n`);
        res.write(`data: ${JSON.stringify({ choices: [], usage: { prompt_tokens: 18, completion_tokens: 12 } })}\n\n`);
        res.write("data: [DONE]\n\n");
        res.end();
      } else {
        const out = JSON.stringify({
          id: `e2e-mock-${reqCounter}`,
          choices: [{ message: { content: answer }, finish_reason: "stop" }],
          usage: { prompt_tokens: 18, completion_tokens: 12 },
        });
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(out);
      }
    });
  });
  return new Promise((resolve) => {
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

async function apiCall(page, session, payload) {
  return page.evaluate(async ({ session, payload }) => {
    const res = await fetch("/api", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Studio": session },
      body: JSON.stringify(payload),
    });
    const ct = res.headers.get("content-type") || "";
    const body = ct.includes("octet-stream") ? await res.text() : await res.json();
    return { status: res.status, body };
  }, { session, payload });
}

const mock = await startMockLlm();
const server = spawn(
  process.env.PYTHON || "python",
  ["-m", "apps.host.server", "--no-browser", "--port", "0", "--home", home, "--library", library],
  { cwd: root, stdio: ["ignore", "pipe", "inherit"] },
);

let browser;
const pageErrors = [];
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
    join(process.env.LOCALAPPDATA || "", "ms-playwright/chromium-1243/chrome-win64/chrome.exe"),
  ].find((p) => p && existsSync(p));

  browser = await chromium.launch({ executablePath });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.setDefaultTimeout(10000);
  page.on("pageerror", (e) => pageErrors.push(e.message));

  const click = (name) => page.getByRole("button", { name, exact: true }).click();
  await page.goto(url);
  const session = await page.locator("meta[name=studio-session]").getAttribute("content");
  if (!session) throw Error("Missing studio-session token");

  // Create project + import synthetic witness with 2 distinct sentences
  await click("新建项目");
  await page.locator("[name=title]").fill("Runtime E2E 合成校读");
  await page.locator("[name=question]").fill("甲本两处刻痕记载如何互相限定？");
  await click("创建并打开");
  await expect(page.getByTestId("mode-badge")).toHaveText("运行时连接");

  await click("项目与馆藏");
  await page.locator("[name=file]").setInputFiles({
    name: "witness_e2e.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("🌿 甲本第一处记载三道刻痕。\n甲本第二处另记仅存两道。"),
  });
  await page.locator("[name=edition]").fill("甲稿E2E");
  await click("导入");
  await expect(page.getByRole("status")).toContainText("已保存");

  // Helper to get project ID and current revision from UI API
  const readProject = async (projectId) => {
    const res = await apiCall(page, session, { op: "load", id: projectId });
    if (res.status !== 200) throw Error(`load failed: ${JSON.stringify(res.body)}`);
    return res.body;
  };
  const listRes = await apiCall(page, session, { op: "bootstrap" });
  const projectId = listRes.body.projects[0].id;
  let snap = await readProject(projectId);
  const src = snap.sources[0];

  const act = async (op, data = {}, expectStatus = 200) => {
    const res = await apiCall(page, session, {
      op,
      id: projectId,
      expected: snap.run.revision,
      command: `e2e-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
      data,
    });
    if (res.status !== expectStatus) {
      throw Error(`op=${op} expected ${expectStatus}, got ${res.status}: ${JSON.stringify(res.body)}`);
    }
    if (expectStatus === 200 && res.body && res.body.run) {
      snap = res.body;
    }
    return res.body;
  };

  // Quote 2 passages (Unicode code-point offsets), create 1 claim & respond
  const chars = Array.from(src.text);
  const nlIdx = chars.indexOf("\n");
  const q1 = chars.slice(0, nlIdx).join("");
  const q2 = chars.slice(nlIdx + 1).join("");
  await act("quote", { source: src.id, start: 0, end: nlIdx, quote: q1 });
  const evA = snap.evidence[0].id;
  await act("quote", { source: src.id, start: nlIdx + 1, end: chars.length, quote: q2 });
  const evB = snap.evidence[1].id;

  await act("claim", { refs: [evA], text: "甲本第一处载有三道刻痕。" });
  const claimId = snap.claims[0].id;
  await act("respond", { id: claimId, objection: "是否另有相反记载？", reply: "仅限第一处字面。" });

  // Configure distinct mock loopback models for each role
  for (const [role, model] of [
    ["主研", "mock-researcher"],
    ["中文写作", "mock-writer-zh"],
    ["英文写作", "mock-writer-en"],
    ["审稿", "mock-reviewer"],
  ]) {
    await act("configure", {
      role,
      provider: "Ollama",
      model,
      port: String(mock.port),
      currency: "CNY",
      budget: 0,
    });
  }

  // Reload project in browser so UI reflects imported quotes, claim & model config
  await page.reload();
  await page.locator(".project-line").first().click();

  // --- FLOW A: ChapterDesk -> chapterPlan -> ResearchDiscussion queue -> stepPreview/step/decide -> chapterSave(queue) ---
  await click("文稿与出版");
  await click("启用章节模式");
  await expect(page.locator(".rt-status")).toContainText("已保存");
  snap = await readProject(projectId);
  const argChapter = snap.work.paper.chapters[1];
  if (!argChapter || argChapter.kind !== "argument") {
    throw Error("Expected argument chapter at index 1");
  }

  // Plan research task and reload UI so ResearchQueue reflects the active queue
  await act("chapterPlan", { id: argChapter.id, lang: "zh", mode: "research" });
  await page.reload();
  await page.locator(".project-line").first().click();
  // Run through ResearchDiscussion UI queue: stepPreview -> consent -> execute -> accept
  await page.getByRole("button", { name: "研究讨论", exact: true }).click();
  await page.getByRole("button", { name: "预览本步请求", exact: true }).click();
  await page.locator("input[type=number][step='0.000001']").fill("0");
  await page.getByText(/我授权向/).click();
  await page.getByRole("button", { name: "执行本步", exact: true }).click();
  await expect(page.getByRole("button", { name: "采纳意见并推进", exact: true })).toBeVisible({ timeout: 15000 });
  await page.getByRole("button", { name: "采纳意见并推进", exact: true }).click();
  await expect(page.locator(".rt-status")).toContainText("已保存");

  snap = await readProject(projectId);
  const researchQueue = snap.work.completedQueues.at(-1);
  if (!researchQueue?.chapter?.reusable || !researchQueue?.chapter?.fingerprintMatch) {
    throw Error(`Expected reusable research queue, got ${JSON.stringify(researchQueue?.chapter)}`);
  }

  // Plan write task passing accepted researchQueue
  await act("chapterPlan", {
    id: argChapter.id,
    lang: "zh",
    mode: "write",
    researchQueue: researchQueue.id,
  });
  const writePreview = await act("stepPreview");
  if (!writePreview.preview.includes("研读记录")) {
    throw Error("Write preview missing handed-off research opinion");
  }
  await act("step", { preview: writePreview.preview, limit: 0, consent: true });
  await act("decide", { decision: "accept" });

  snap = await readProject(projectId);
  const writeQueue = snap.work.completedQueues.at(-1);
  if (!writeQueue?.chapter?.reusable || !writeQueue?.chapter?.fingerprintMatch) {
    throw Error(`Expected reusable write queue, got ${JSON.stringify(writeQueue?.chapter)}`);
  }

  // Save chapter linked to reusable writeQueue via API (mirrors UI select + save)
  const zhDraft = `甲稿所载刻痕需结合版本范围加以限定。[[${evA}]]`;
  await act("chapterSave", {
    id: argChapter.id,
    lang: "zh",
    title: argChapter.zh.title,
    author: "AuthorE2E",
    text: zhDraft,
    queue: writeQueue.id,
  });

  // Verify previously reusable queues are now marked non-reusable with exact fingerprintMatch: false
  snap = await readProject(projectId);
  for (const qid of [researchQueue.id, writeQueue.id]) {
    const q = snap.work.completedQueues.find((x) => x.id === qid);
    if (q?.chapter?.reusable !== false || q?.chapter?.fingerprintMatch !== false || !q?.chapter?.staleReason) {
      throw Error(`Queue ${qid} should be invalidated after chapterSave: ${JSON.stringify(q?.chapter)}`);
    }
  }

  // Complete review -> revise -> accept across all chapters (zh & en) and assemble
  await act("chapterReview", {
    id: argChapter.id,
    lang: "zh",
    reviewer: "ReviewerE2E",
    decision: "revise",
    note: "请明确限定第一处范围",
  });
  await act("chapterSave", {
    id: argChapter.id,
    lang: "zh",
    title: argChapter.zh.title,
    author: "AuthorE2E",
    text: `仅就甲稿第一处而言载有三道刻痕。[[${evA}]]`,
    response: "已明确限定第一处",
  });
  for (const lang of ["zh", "en"]) {
    for (const ch of snap.work.paper.chapters) {
      if (!(lang === "zh" && ch.id === argChapter.id)) {
        const text = lang === "zh"
          ? `本节围绕甲本证据展开限定讨论。[[${ch.refs[0]}]]`
          : `This standalone English section examines the cited witness excerpt. [[${ch.refs[0]}]]`;
        await act("chapterSave", { id: ch.id, lang, title: ch[lang].title, author: "AuthorE2E", text });
      }
      await act("chapterReview", {
        id: ch.id,
        lang,
        reviewer: "ReviewerE2E",
        decision: "accept",
        note: "E2E checked",
      });
    }
    await act("paperAssemble", { lang, title: lang === "zh" ? "合成校读" : "Synthetic Reading", overwrite: true });
  }

  // --- FLOW B: SupportDesk -> self-review block -> counter-evidence -> response -> 4-review -> formal export +/- -> restore ---
  await page.reload();
  await page.locator(".project-line").first().click();
  await page.getByRole("button", { name: "证据与论证", exact: true }).click();
  await expect(page.getByText("已获支持 0/1")).toBeVisible();

  await page.locator("summary").filter({ hasText: "未判定" }).first().click();
  await page.getByLabel("证据关系", { exact: true }).selectOption("supports");
  await page.getByLabel("主张类型", { exact: true }).selectOption("paraphrase");
  await page.getByPlaceholder("提出或记录人姓名").fill("ProposerE2E");
  await page.getByPlaceholder("说明该段原文与主张之间的关系").fill("合成样例字面一致");
  await click("提出判定");
  await expect(page.getByText("支持 · 待复核")).toBeVisible();

  // Self-review must be blocked in UI
  await page.locator("summary").filter({ hasText: "支持 · 待复核" }).click();
  await page.getByPlaceholder("独立复核人姓名").fill("AuthorE2E");
  await expect(page.getByText(/主张或关联章节作者不能自行确认/)).toBeVisible();
  await expect(page.getByRole("button", { name: "提交独立复核" })).toBeDisabled();

  // Independent confirmation
  await page.getByPlaceholder("独立复核人姓名").fill("CheckerE2E");
  await page.getByPlaceholder("复核依据及限制").fill("独立核对合成样例");
  await page.getByLabel("复核结论", { exact: true }).selectOption("confirmed");
  await click("提交独立复核");
  await expect(page.getByText("已获支持 1/1")).toBeVisible();

  // Add counter-evidence (`weakens`) via 2nd quote
  snap = await readProject(projectId);
  await act("supportPropose", {
    claim: claimId,
    evidence: evB,
    relation: "weakens",
    claimType: "inference",
    assessor: "ProposerE2E",
    rationale: "第二处仅记两道，构成范围反证",
  });
  const wkRow = snap.work.support.items.find((x) => x.evidence === evB);
  await act("supportReview", { id: wkRow.id, reviewer: "CheckerE2E", decision: "confirmed", note: "反证成立" });

  // Draft export works before approval; formal export is blocked
  const preDraft = await act("export", { format: "md", lang: "en", formal: false });
  if (!String(preDraft).includes("DRAFT")) throw Error("Pre-approval draft export missing DRAFT marker");
  await act("export", { format: "md", lang: "en", formal: true }, 400);

  // 4-review completes, yet approve is blocked until counter-evidence responded
  for (const area of ["文献", "方法", "论证", "语言"]) {
    await act("review", { area, name: "ChairE2E", note: "Synthetic 4-review" });
  }
  await act("approve", { name: "ChairE2E" }, 400);

  // Respond to counter-evidence, re-run 4-review, approve, and verify formal export succeeds
  await act("supportRespond", { id: wkRow.id, decision: "preserved", name: "ChairE2E", note: "保留范围分歧" });
  for (const area of ["文献", "方法", "论证", "语言"]) {
    await act("review", { area, name: "ChairE2E", note: "Synthetic 4-review" });
  }
  await act("approve", { name: "ChairE2E" });
  const approvedRev = snap.run.revision;
  const formalMd = await act("export", { format: "md", lang: "en", formal: true });
  if (!String(formalMd).includes("Approved")) throw Error("Formal export missing Approved marker");

  // History restore clears approval, blocks formal export, preserves draft export
  await act("restore", { revision: approvedRev - 2 });
  if (snap.work.approved !== null) throw Error("Restore failed to clear approval");
  await act("export", { format: "md", lang: "en", formal: true }, 400);
  const postDraft = await act("export", { format: "md", lang: "en", formal: false });
  if (!String(postDraft).includes("DRAFT")) throw Error("Post-restore draft export missing DRAFT marker");

  if (pageErrors.length > 0) {
    throw Error(`Page errors detected: ${pageErrors.join(" | ")}`);
  }
  console.log("Studio runtime E2E OK: chapterPlan/queue/save(queue)/reusable, support gate/self-review/counter-evidence/formal export +/-, and history restore verified.");
} finally {
  await browser?.close();
  if (server.exitCode === null) {
    const done = once(server, "exit");
    server.kill();
    await done;
  }
  mock.server.close();
  rmSync(home, { recursive: true, force: true, maxRetries: 4 });
}
