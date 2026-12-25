import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ChapterDesk } from "../ChapterDesk";
import type { Desk } from "../ResearchBar";
import type { ChapterItem, PaperState } from "../adapters/chapters";

const EV_A = "aaaa1111bbbb2222";
const EV_B = "cccc3333dddd4444";

function makeChapter(
  id: string,
  kind: ChapterItem["kind"],
  claimIds: string[],
  refs: string[],
  zhTitle: string,
  enTitle: string,
  overrides?: {
    zh?: Partial<ChapterItem["zh"]>;
    en?: Partial<ChapterItem["en"]>;
  },
): ChapterItem {
  const claimRefs: Record<string, string[]> = {};
  claimIds.forEach((cid, idx) => {
    claimRefs[cid] = [refs[Math.min(idx, refs.length - 1)]!];
  });
  return {
    id,
    kind,
    claimIds,
    refs,
    claimRefs,
    goal: `目标：围绕 ${zhTitle} 展开论证并保留反例。`,
    zh: {
      title: zhTitle,
      text: "",
      author: "",
      paragraphs: [],
      review: null,
      history: [],
      basis: "b1",
      revision: 3,
      stale: false,
      ...overrides?.zh,
    },
    en: {
      title: enTitle,
      text: "",
      author: "",
      paragraphs: [],
      review: null,
      history: [],
      basis: "b1",
      revision: 3,
      stale: false,
      ...overrides?.en,
    },
  };
}

function makeDesk(options?: {
  paper?: PaperState | null;
  drafts?: { zh: string; en: string };
  titles?: { zh: string; en: string };
  saveImpl?: Desk["save"];
  confirmImpl?: Desk["confirmAction"];
  completedQueues?: unknown[];
  discussion?: unknown[];
  events?: { revision: number; kind: string; label: string; time: number }[];
  approved?: { name: string; time: number } | null;
  roles?: Record<string, string>;
  roleProfiles?: Record<string, { model: string; url: string }>;
}): Desk {
  const save = options?.saveImpl ?? vi.fn().mockResolvedValue(true);
  const confirmAction =
    options?.confirmImpl ?? vi.fn().mockResolvedValue(false);
  const report = vi.fn();
  const navigate = vi.fn();
  return {
    save,
    report,
    navigate,
    confirmAction,
    home: {
      projects: [],
      catalog: [],
      roles: ["主研", "中文写作", "英文写作", "审稿"],
      providers: {},
    },
    s: {
      schemaVersion: 1,
      mode: "runtime",
      project: { id: "p1", name: "校读示例", question: "甲本如何记载刻痕？" },
      sources: [
        {
          id: "s1",
          projectId: "p1",
          title: "甲本",
          edition: "1845 稿本",
          language: "de",
          locator: "本地快照",
          text: "有三道刻痕。尚待核查。",
          revision: 1,
          review: "pending",
          hash: "h1",
        },
      ],
      evidence: [
        {
          id: EV_A,
          sourceId: "s1",
          sourceRevision: 1,
          start: 0,
          end: 6,
          quote: "有三道刻痕。",
          status: "matched",
          line: 1,
          printedPage: "12a",
        },
        {
          id: EV_B,
          sourceId: "s1",
          sourceRevision: 1,
          start: 6,
          end: 11,
          quote: "尚待核查。",
          status: "matched",
          line: 2,
          printedPage: "12b",
        },
      ],
      claims: [
        {
          id: "c1",
          text: "仅就甲稿可读到三道刻痕。",
          evidenceIds: [EV_A],
          objection: "可能有缺失",
          reply: "限甲本",
          author: "研究者",
          state: "resolved",
          status: "pending",
        },
        {
          id: "c2",
          text: "其余段落仍待进一步校勘。",
          evidenceIds: [EV_B],
          objection: null,
          reply: "",
          author: "研究者",
          state: "pending",
          status: "pending",
        },
      ],
      run: {
        id: "p1",
        revision: 10,
        phase: "Running",
        spentMicros: 0,
        currency: "CNY",
        budgetMicros: 0,
      },
      events: options?.events ?? [
        { revision: 3, kind: "chapterSave", label: "保存章节修订", time: 1 },
      ],
      work: {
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
        completedQueues: options?.completedQueues ?? [],
        alerts: [],
        method: "双稿对读",
        discussion: options?.discussion ?? [],
        drafts: options?.drafts ?? { zh: "", en: "" },
        titles: options?.titles ?? { zh: "", en: "" },
        approved: options?.approved ?? null,
        reviews: {},
        roles: options?.roles ?? {},
        roleProfiles: options?.roleProfiles ?? {},
        profiles: {},
        calls: [],
        paper: options?.paper === undefined ? null : options.paper,
      },
    } as unknown as Desk["s"],
  };
}

describe("ChapterDesk", () => {
  it("explains chapter mode lock-in before enabling and forwards selected intro/conclusion scope", async () => {
    const user = userEvent.setup();
    const desk = makeDesk({ paper: null });
    render(<ChapterDesk {...desk} />);

    expect(screen.getByText(/无一键清空/)).toBeInTheDocument();
    expect(screen.getByText(/两稿均按章节重新合成为全文/)).toBeInTheDocument();

    const checkboxes = screen.getAllByRole("checkbox");
    // Uncheck second claim in intro scope (index 1)
    await user.click(checkboxes[1]!);
    await user.click(screen.getByRole("button", { name: "启用章节模式" }));

    expect(desk.save).toHaveBeenCalledWith("paperOutline", {
      introClaimIds: ["c1"],
      conclusionClaimIds: ["c1", "c2"],
    });
  });

  it("preserves unsaved drafts across zh/en switches and keeps input on failed save (409)", async () => {
    const user = userEvent.setup();
    const save = vi.fn().mockResolvedValue(false);
    const ch = makeChapter("ch1", "argument", ["c1"], [EV_A], "论证 1", "Argument 1");
    const paper: PaperState = {
      chapters: [ch],
      terms: [],
      issues: [],
      assembled: { zh: false, en: false },
    };
    const desk = makeDesk({ paper, saveImpl: save });
    render(<ChapterDesk {...desk} />);

    await user.type(screen.getByLabelText("章节作者"), "Alice");
    const editor = screen.getByLabelText("章节正文");
    fireEvent.change(editor, {
      target: { value: `甲本记载刻痕。[[${EV_A}]]` },
    });

    // Switch to English, edit, switch back to Chinese — both drafts survive
    await user.click(screen.getByRole("tab", { name: /English/ }));
    fireEvent.change(screen.getByLabelText("章节正文"), {
      target: { value: `English witness note [[${EV_A}]]` },
    });
    await user.click(screen.getByRole("tab", { name: /中文/ }));
    expect(screen.getByLabelText("章节正文")).toHaveValue(`甲本记载刻痕。[[${EV_A}]]`);

    // Failed save (e.g. HTTP 409) retains user input and shows refresh hint
    await user.click(screen.getByRole("button", { name: "保存本章" }));
    expect(save).toHaveBeenCalledWith(
      "chapterSave",
      expect.objectContaining({ id: "ch1", lang: "zh", author: "Alice" }),
    );
    expect(screen.getByText(/保存未成功/)).toBeInTheDocument();
    expect(screen.getByLabelText("章节正文")).toHaveValue(`甲本记载刻痕。[[${EV_A}]]`);
  });

  it("blocks invalid citation tokens, displays verbatim evidence quotes and term variants", async () => {
    const ch = makeChapter("ch1", "argument", ["c1"], [EV_A], "论证 1", "Argument 1", {
      zh: {
        text: `原稿刻痕需要核对。[[${EV_A}]]`,
        author: "Alice",
        paragraphs: [
          {
            id: "p000111122223333",
            text: `原稿刻痕需要核对。[[${EV_A}]]`,
            refs: [EV_A],
            claimIds: ["c1"],
          },
        ],
      },
    });
    const paper: PaperState = {
      chapters: [ch],
      terms: [{ zh: "刻线", en: "incision", zhVariants: ["刻痕"], enVariants: [] }],
      issues: [
        {
          lang: "zh",
          id: "ch1",
          paragraph: "p000111122223333",
          message: "术语变体「刻痕」，请核对「刻线」",
        },
      ],
      assembled: { zh: false, en: false },
    };
    const desk = makeDesk({ paper });
    render(<ChapterDesk {...desk} />);

    // Verbatim quote and paragraph term warning render cleanly
    expect(screen.getByText("有三道刻痕。")).toBeInTheDocument();
    expect(screen.getAllByText(/术语变体「刻痕」/).length).toBeGreaterThanOrEqual(1);

    // Malformed token + out-of-scope ref disable save
    const editor = screen.getByLabelText("章节正文");
    fireEvent.change(editor, {
      target: { value: `坏标记 [[bad]] 与越界 [[${EV_B}]]` },
    });
    expect(screen.getByText(/畸形或未闭合/)).toBeInTheDocument();
    expect(screen.getAllByText(/引用越界/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("button", { name: "保存本章" })).toBeDisabled();
  });

  it("enforces explicit overwrite confirmation on paperAssemble and honors rejection", async () => {
    const user = userEvent.setup();
    const confirmAction = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
    const save = vi.fn().mockResolvedValue(true);
    const ch = makeChapter("ch1", "argument", ["c1"], [EV_A], "论证 1", "Argument 1", {
      zh: { text: `甲本记载。[[${EV_A}]]`, author: "Alice" },
    });
    const paper: PaperState = {
      chapters: [ch],
      terms: [],
      issues: [],
      assembled: { zh: false, en: false },
    };
    const desk = makeDesk({
      paper,
      drafts: { zh: "手工编写的旧全文", en: "" },
      titles: { zh: "旧标题", en: "" },
      saveImpl: save,
      confirmImpl: confirmAction,
    });
    render(<ChapterDesk {...desk} />);

    await user.click(screen.getByRole("button", { name: "合成中文全文" }));
    expect(confirmAction).toHaveBeenCalledTimes(1);
    expect(save).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "合成中文全文" }));
    expect(confirmAction).toHaveBeenCalledTimes(2);
    expect(save).toHaveBeenCalledWith("paperAssemble", {
      lang: "zh",
      title: "旧标题",
      overwrite: true,
    });
  });

  it("enforces self-review prohibition and revision-response loop after revise decision", async () => {
    const user = userEvent.setup();
    const chPending = makeChapter("ch1", "argument", ["c1"], [EV_A], "论证 1", "Argument 1", {
      zh: { text: `甲本记载。[[${EV_A}]]`, author: "Alice" },
    });
    const paperPending: PaperState = {
      chapters: [chPending],
      terms: [],
      issues: [],
      assembled: { zh: false, en: false },
    };
    const desk = makeDesk({ paper: paperPending });
    const view = render(<ChapterDesk {...desk} />);

    // Self-review blocked
    await user.type(screen.getByLabelText("独立审阅人"), "alice");
    await user.type(screen.getByLabelText("审稿意见"), "尝试自审");
    expect(screen.getByText(/不能担任独立审稿人/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "提交审稿记录" })).toBeDisabled();

    // Rerender with a `revise` decision: save requires changed text AND response
    const chRevise = makeChapter("ch1", "argument", ["c1"], [EV_A], "论证 1", "Argument 1", {
      zh: {
        text: `甲本记载。[[${EV_A}]]`,
        author: "Alice",
        review: {
          decision: "revise",
          reviewer: "Bob",
          note: "需限定仅针对甲本",
          revision: 5,
        },
      },
    });
    view.rerender(
      <ChapterDesk
        {...makeDesk({
          paper: { ...paperPending, chapters: [chRevise] },
        })}
      />,
    );
    expect(screen.getByText(/独立审稿要求退修/)).toBeInTheDocument();
    const saveBtn = screen.getByRole("button", { name: "保存修订" });
    expect(saveBtn).toBeDisabled();

    await user.type(screen.getByLabelText("修订说明"), "已限定版本范围");
    expect(saveBtn).toBeDisabled(); // text unchanged

    const editor = screen.getByLabelText("章节正文");
    fireEvent.change(editor, {
      target: { value: `仅就甲本而言有刻痕。[[${EV_A}]]` },
    });
    expect(saveBtn).toBeEnabled();
  });

  it("marks stale and missing-opinion chapter queues non-reusable and disables selection", async () => {
    const user = userEvent.setup();
    const ch = makeChapter("ch1", "argument", ["c1"], [EV_A], "论证 1", "Argument 1", {
      zh: { text: `甲本记载。[[${EV_A}]]`, author: "Alice", revision: 6 },
    });
    const paper: PaperState = {
      chapters: [ch],
      terms: [],
      issues: [],
      assembled: { zh: false, en: false },
    };
    const oldReviewQueue = {
      id: "q_old_rev",
      revision: 4,
      refs: [EV_A],
      cursor: 0,
      status: "completed",
      chapter: { id: "ch1", lang: "zh", mode: "review", fingerprint: "fp1" },
      steps: [{ role: "审稿", brief: "审", passPrevious: false, provider: "Ollama", model: "m", status: "accepted", result: 0 }],
    };
    const lostResearchQueue = {
      id: "q_lost_res",
      revision: 7,
      refs: [EV_A],
      cursor: 0,
      status: "completed",
      chapter: { id: "ch1", lang: "zh", mode: "research", fingerprint: "fp2" },
      steps: [{ role: "主研", brief: "研", passPrevious: false, provider: "Ollama", model: "m", status: "accepted", result: 99 }],
    };
    const desk = makeDesk({
      paper,
      completedQueues: [oldReviewQueue, lostResearchQueue],
      discussion: [{ text: "旧意见", role: "审稿", via: "Ollama", time: 1 }],
    });
    render(<ChapterDesk {...desk} />);

    await user.click(screen.getByRole("tab", { name: "模型单步排队" }));
    expect(screen.getAllByText(/已过期\/不可复用/).length).toBe(2);
    expect(screen.getAllByText(/原始研读意见不可定位/).length).toBeGreaterThanOrEqual(1);
    const resOption = screen.getByRole("option", { name: /q_lost_r/ }) as HTMLOptionElement;
    expect(resOption.disabled).toBe(true);
  });

  it("trusts backend reusable and fingerprintMatch annotations over revision heuristic", async () => {
    const user = userEvent.setup();
    const ch = makeChapter("ch1", "argument", ["c1"], [EV_A], "论证 1", "Argument 1", {
      zh: { text: `甲本记载。[[${EV_A}]]`, author: "Alice", revision: 6 },
    });
    const paper: PaperState = {
      chapters: [ch],
      terms: [],
      issues: [],
      assembled: { zh: false, en: false },
    };
    const annotatedStaleQueue = {
      id: "q_backend_stale",
      revision: 9,
      refs: [EV_A],
      cursor: 0,
      status: "completed",
      chapter: {
        id: "ch1",
        lang: "zh",
        mode: "write",
        fingerprint: "fp_mismatch",
        fingerprintMatch: false,
        reusable: false,
        staleReason: "章节指纹已变化，旧任务不可复用",
      },
      steps: [{ role: "中文写作", brief: "写", passPrevious: false, provider: "Ollama", model: "m", status: "accepted", result: 0 }],
    };
    const desk = makeDesk({
      paper,
      completedQueues: [annotatedStaleQueue],
      discussion: [{ text: "旧草稿", role: "中文写作", via: "Ollama", time: 1 }],
    });
    render(<ChapterDesk {...desk} />);

    const option = screen.getByRole("option", { name: /q_backen/ }) as HTMLOptionElement;
    expect(option.disabled).toBe(true);
    expect(option.textContent).toContain("章节指纹已变化");

    await user.click(screen.getByRole("tab", { name: "模型单步排队" }));
    expect(screen.getAllByText(/章节指纹已变化/).length).toBeGreaterThanOrEqual(2);
  });

  it("shows desync warning and never claims approval after history restore", () => {
    const ch = makeChapter("ch1", "argument", ["c1"], [EV_A], "论证 1", "Argument 1", {
      zh: {
        text: `修订版。[[${EV_A}]]`,
        author: "Alice",
        review: { decision: "accept", reviewer: "Bob", note: "ok", revision: 8 },
        history: [
          {
            title: "论证 1",
            text: `初稿。[[${EV_A}]]`,
            author: "Alice",
            paragraphs: [],
            review: null,
            basis: "b0",
            revision: 4,
          },
        ],
      },
      en: {
        text: `Revised. [[${EV_A}]]`,
        author: "Alice",
        review: { decision: "accept", reviewer: "Bob", note: "ok", revision: 8 },
      },
    });
    const desk = makeDesk({
      paper: {
        chapters: [ch],
        terms: [],
        issues: [{ lang: "zh", id: "", paragraph: "", message: "全文尚未合成或已另行改动" }],
        assembled: { zh: false, en: true },
      },
      approved: null,
    });
    render(<ChapterDesk {...desk} />);

    expect(screen.getByText("中文全文脱节")).toBeInTheDocument();
    expect(screen.getByText("English 已同步")).toBeInTheDocument();
    expect(screen.queryByText(/已由 .* 批准/)).not.toBeInTheDocument();
    expect(screen.getByText(/独立审稿与历史 \(1\)/)).toBeInTheDocument();
  });
});
