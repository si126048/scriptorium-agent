import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SwarmDesk } from "../SwarmDesk";
import type { Home } from "../adapters/runtime";
import type { Snapshot } from "../contracts/studio-contract";

const mockRun = {
  id: "run-1",
  preset: "textology_10k",
  status: "awaiting_continue" as const,
  stage: "archaeology",
  interactionMode: "interactive" as const,
  languages: ["zh" as const],
  question: "1845与1888版本中的实践概念演进",
  hypothesis: "1888年改写凸显政治化转向",
  createdAt: 1700000000,
  updatedAt: 1700000010,
  totalChars: 2400,
  targetTotalChars: 11500,
  evidenceCount: 6,
  lexiconCount: 2,
  callCount: 2,
  maxCalls: 45,
  inputTokens: 400,
  outputTokens: 600,
  usageUnknownCount: 0,
  steerings: [],
  agents: {
    "stage1-archivist": {
      id: "stage1-archivist",
      role: "文本考古员",
      status: "done" as const,
      provider: "Qwen",
      model: "deepseek-v4.1-flash-1214",
      text: "已锚定 6 条原典引文。",
      tools: [{ name: "extract_evidence", ok: true, summary: "anchored [[a1]]" }],
      retries: 0,
      chars: 11,
    },
  },
  sections: [
    {
      id: "sec-1",
      kind: "intro" as const,
      title: "一、版本流传与文本现场",
      goal: "核对双稿范围",
      refs: ["a1"],
      chars: { zh: 1200 },
      status: "done" as const,
    },
  ],
  diffs: [
    {
      query: "umwälzende",
      editionA: "1845稿本",
      editionB: "1888刊本",
      similarity: 0.72,
      inlineDiff: "[-umwälzende-] {+revolutionäre+} Praxis",
    },
  ],
  notes: { symptomatic: "存在理论断裂。", critic: "警惕过度诠释。" },
  awaitingStage: "debate",
};

function makeSnapshot(withRun = false): Snapshot {
  return {
    schemaVersion: 1,
    mode: "runtime",
    project: {
      id: "p1",
      name: "提纲文本学",
      question: "1845与1888版本中的实践概念演进",
    },
    sources: [
      {
        id: "s1",
        projectId: "p1",
        title: "关于费尔巴哈的提纲",
        edition: "1845稿本",
        language: "de",
        locator: "local",
        text: "umwälzende Praxis",
        revision: 1,
        printedPage: null,
        filePage: 1,
        review: "pending",
      },
    ],
    evidence: [
      {
        id: "a1",
        sourceId: "s1",
        sourceRevision: 1,
        start: 0,
        end: 17,
        quote: "umwälzende Praxis",
        status: "matched",
        line: 1,
        page: 1,
      },
    ],
    claims: [],
    run: {
      id: "p1",
      revision: 1,
      phase: "Running",
      spentMicros: 0,
      currency: "CNY",
      budgetMicros: 0,
      pending: null,
    },
    events: [],
    work: {
      swarms: withRun ? [mockRun] : [],
      lexicon: withRun
        ? [
            {
              id: "lex-1",
              term: "umwälzende Praxis",
              originalLang: "de",
              variants: ["revolutionäre Praxis"],
              preferredZh: "变革的实践",
              preferredEn: "revolutionizing practice",
              note: "1888改写",
              refs: ["a1"],
            },
          ]
        : [],
      governanceMode: "autopilot",
      budgetPolicy: "soft",
      proofs: [],
      annotations: {},
      noteProposals: [],
      bibliography: [],
      bibHistory: [],
      bibConflicts: {},
      bibBindings: {},
      figures: [],
      searches: [],
      accesses: [],
      queue: null,
      completedQueues: [],
      alerts: [],
      method: "双稿对读",
      discussion: [],
      drafts: { zh: "", en: "" },
      titles: { zh: "", en: "" },
      approved: null,
      reviews: {},
      roles: { 主研: "Qwen", 审稿: "Qwen" },
      roleProfiles: {
        主研: { model: "deepseek-v4.1-flash-1214", url: "https://dashscope.aliyuncs.com" },
        审稿: { model: "glm-5.4", url: "https://dashscope.aliyuncs.com" },
      },
      profiles: {},
      calls: [],
    },
  };
}

const home: Home = {
  projects: [],
  catalog: [],
  roles: ["主研", "校勘", "审稿", "中文写作", "英文写作"],
  providers: {
    Qwen: {
      env: "DASHSCOPE_API_KEY",
      configured: true,
      url: "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
      protocol: "chat",
      local: false,
      capabilities: ["text", "streaming"],
    },
  },
};

describe("SwarmDesk", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    document.head.innerHTML = '<meta name="studio-session" content="tok-test">';
  });

  it("launches a textology_10k swarm and renders interactive checkpoint", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
      if (String(url) === "/api/swarm/stream") {
        const encoder = new TextEncoder();
        const body = new ReadableStream({
          start(controller) {
            controller.enqueue(
              encoder.encode(
                `id: 1\nevent: token\ndata: ${JSON.stringify({
                  seq: 1,
                  type: "token",
                  runId: "run-1",
                  time: 1,
                  data: { agentId: "stage1-archivist", role: "文本考古员", delta: " 追加流式片段" },
                })}\n\n`,
              ),
            );
            controller.close();
          },
        });
        return new Response(body, {
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
        });
      }
      return new Response(JSON.stringify({ run: mockRun }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    render(
      <SwarmDesk
        s={makeSnapshot(false)}
        home={home}
        save={vi.fn(async () => true)}
        report={vi.fn()}
        navigate={vi.fn()}
        confirmAction={vi.fn(async () => true)}
      />,
    );

    await user.click(screen.getByRole("button", { name: /启动蜂群/ }));
    await waitFor(() =>
      expect(screen.getByText(/等待你确认推进下一阶段/)).toBeInTheDocument(),
    );
    await waitFor(() =>
      expect(screen.getByText(/追加流式片段/)).toBeInTheDocument(),
    );
  });

  it("allows live steering, continuing, and switching to lexicon & diff tab", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      if (String(url) === "/api/swarm/stream") {
        return new Response(new ReadableStream({ start(c) { c.close(); } }), {
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
        });
      }
      const parsed = JSON.parse(String(init?.body || "{}"));
      if (parsed.op === "swarmSteer") {
        return new Response(
          JSON.stringify({
            run: {
              ...mockRun,
              steerings: [{ id: "st-1", message: parsed.data.message, stage: "archaeology", time: 2 }],
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (parsed.op === "swarmContinue") {
        return new Response(
          JSON.stringify({ run: { ...mockRun, status: "running", awaitingStage: null } }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({ run: mockRun }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    render(
      <SwarmDesk
        s={makeSnapshot(true)}
        home={home}
        save={vi.fn(async () => true)}
        report={vi.fn()}
        navigate={vi.fn()}
        confirmAction={vi.fn(async () => true)}
      />,
    );

    const steerInput = screen.getByLabelText("实时插话纠偏指令");
    await user.type(steerInput, "重点比较词源");
    await user.click(screen.getByRole("button", { name: /插话纠偏/ }));
    await waitFor(() => expect(screen.getByText(/重点比较词源/)).toBeInTheDocument());

    await user.click(screen.getByRole("tab", { name: /异文与术语谱系/ }));
    expect(screen.getByText("umwälzende Praxis")).toBeInTheDocument();
    expect(screen.getByText(/\[-umwälzende-\]/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /继续推进下一阶段/ }));
    await waitFor(() =>
      expect(fetchSpy.mock.calls.some(([, i]) => String(i?.body || "").includes("swarmContinue"))).toBe(true),
    );
  });

  it("shows completed section rewrite form", async () => {
    const user = userEvent.setup();
    const completed = makeSnapshot(true);
    completed.work!.swarms![0]!.status = "completed";
    render(
      <SwarmDesk
        s={completed}
        home={home}
        save={vi.fn(async () => true)}
        report={vi.fn()}
        navigate={vi.fn()}
        confirmAction={vi.fn(async () => true)}
      />,
    );
    await user.click(screen.getByRole("button", { name: /局部重写/ }));
    expect(screen.getByPlaceholderText(/输入本节修改\/深挖指令/)).toBeInTheDocument();
  });
});
