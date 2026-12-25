import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ReadingCardDesk } from "../ReadingCardDesk";
import type { Desk } from "../ResearchBar";
import type {
  ReadingCandidateHit,
  ReadingCard,
  ReadingSearchRecord,
} from "../adapters/readings";

vi.mock("../adapters/runtime", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../adapters/runtime")>();
  return {
    ...actual,
    act: vi.fn(),
  };
});

import { act } from "../adapters/runtime";

const EV_A = "aaaa1111bbbb2222";
const EV_B = "cccc3333dddd4444";

function makeCard(overrides?: Partial<ReadingCard>): ReadingCard {
  return {
    schema: "ReadingCard/1",
    id: "card1111",
    methodId: "M07",
    version: "0.1.0-exp",
    revision: 4,
    question: "两稿能否互证？",
    method: "双稿对读",
    refs: [EV_A, EV_B],
    scope: "仅对照两稿字面",
    categories: { [EV_A]: "primary", [EV_B]: "primary" },
    positions: [
      {
        claimId: "c1",
        claimText: "刻痕可能是三道。",
        claimHash: "h1",
        level: "hypothesis",
        supportRefs: [EV_A],
        counterRefs: [],
        reason: "甲稿记载三道",
        challenge: "乙稿措辞可能不同",
        queries: ["刻痕", "拓片"],
      },
      {
        claimId: "c2",
        claimText: "刻痕可能只有两道。",
        claimHash: "h2",
        level: "reconstruction",
        supportRefs: [EV_B],
        counterRefs: [EV_A],
        reason: "乙稿记载两道",
        challenge: "甲稿记载三道",
        queries: [],
      },
    ],
    anchors: {
      [EV_A]: {
        source: "s1",
        work: "W-1",
        expression: "X-1",
        edition: "版本甲",
        witness: "T-1",
        artifact: "A-1",
        original: "orig1",
        textHash: "th1",
        normalizedHash: "nh1",
        catalog: "docA",
        offset: 0,
        mode: "catalog",
        start: 0,
        end: 9,
        quoteHash: "qh1",
        line: 1,
      },
      [EV_B]: {
        source: "s2",
        work: "W-1",
        expression: "X-2",
        edition: "版本乙",
        witness: "T-2",
        artifact: "A-2",
        original: "orig2",
        textHash: "th2",
        normalizedHash: "nh2",
        catalog: "docB",
        offset: 0,
        mode: "frozen",
        start: 0,
        end: 9,
        quoteHash: "qh2",
        line: 1,
      },
    },
    state: "needsEvidence",
    validated: false,
    refuseReasons: ["历史快照只能回查", "解释 1 仍需与正证不重复的反证材料"],
    gaps: ["历史快照只能回查", "解释 1 仍需与正证不重复的反证材料"],
    ...overrides,
  };
}

function makeDesk(options?: {
  cards?: ReadingCard[];
  searches?: ReadingSearchRecord[];
  saveImpl?: Desk["save"];
  saveWithResultImpl?: Desk["saveWithResult"];
  confirmImpl?: Desk["confirmAction"];
}): Desk {
  const save = options?.saveImpl ?? vi.fn().mockResolvedValue(true);
  const saveWithResult = options?.saveWithResultImpl;
  const confirmAction = options?.confirmImpl ?? vi.fn().mockResolvedValue(true);
  return {
    save,
    saveWithResult,
    report: vi.fn(),
    navigate: vi.fn(),
    confirmAction,
    home: {
      projects: [],
      catalog: [
        { id: "docA", title: "甲本", author: "A", topic: "", edition: "版A", lang: "zh", status: "ok" },
        { id: "docB", title: "乙本", author: "B", topic: "", edition: "版B", lang: "zh", status: "ok" },
      ],
      roles: ["主研"],
      providers: {},
    },
    s: {
      schemaVersion: 1,
      mode: "runtime",
      project: { id: "p1", name: "M07 样例", question: "两稿能否互证？" },
      sources: [
        { id: "s1", projectId: "p1", title: "文稿1", edition: "版本甲", language: "zh", locator: "", text: "甲本记录三道刻痕。", revision: 1, review: "pending", hash: "th1" },
        { id: "s2", projectId: "p1", title: "文稿2", edition: "版本乙", language: "zh", locator: "", text: "乙本记载两道刻痕。", revision: 1, review: "pending", hash: "th2" },
      ],
      evidence: [
        { id: EV_A, sourceId: "s1", sourceRevision: 1, start: 0, end: 9, quote: "甲本记录三道刻痕。", status: "matched", line: 1 },
        { id: EV_B, sourceId: "s2", sourceRevision: 1, start: 0, end: 9, quote: "乙本记载两道刻痕。", status: "matched", line: 1 },
      ],
      claims: [
        { id: "c1", text: "刻痕可能是三道。", evidenceIds: [EV_A], objection: null, reply: "", author: "研究者", state: "pending", status: "pending" },
        { id: "c2", text: "刻痕可能只有两道。", evidenceIds: [EV_B], objection: null, reply: "", author: "研究者", state: "pending", status: "pending" },
      ],
      run: { id: "p1", revision: 4, phase: "Running", spentMicros: 0, currency: "CNY", budgetMicros: 0 },
      events: [],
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
        completedQueues: [],
        alerts: [],
        method: "双稿对读",
        discussion: [],
        drafts: { zh: "", en: "" },
        titles: { zh: "", en: "" },
        approved: null,
        reviews: {},
        roles: {},
        roleProfiles: {},
        profiles: {},
        calls: [],
        readingCards: options?.cards ?? [],
        readingSearches: options?.searches ?? [],
      },
    } as unknown as Desk["s"],
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("ReadingCardDesk", () => {
  it("never pre-selects primary category, blocks incomplete drafts, and omits validated/status/review on save", async () => {
    const user = userEvent.setup();
    const save = vi.fn().mockResolvedValue(true);
    const desk = makeDesk({ saveImpl: save });
    render(<ReadingCardDesk {...desk} />);

    await user.selectOptions(screen.getByLabelText("解释 1 主张"), "c1");
    await user.selectOptions(screen.getByLabelText("解释 2 主张"), "c2");
    fireEvent.change(screen.getByLabelText("适用范围"), { target: { value: "仅限两稿字面" } });
    fireEvent.change(screen.getByLabelText("解释 1 理由"), { target: { value: "甲稿文字支持" } });
    fireEvent.change(screen.getByLabelText("解释 1 质疑"), { target: { value: "乙稿是否冲突" } });
    fireEvent.change(screen.getByLabelText("解释 1 补证短语"), { target: { value: "刻痕, 拓片" } });
    fireEvent.change(screen.getByLabelText("解释 2 理由"), { target: { value: "乙稿文字支持" } });
    fireEvent.change(screen.getByLabelText("解释 2 质疑"), { target: { value: "甲稿是否冲突" } });
    fireEvent.change(screen.getByLabelText("解释 2 补证短语"), { target: { value: "刻痕" } });

    // Category selects start empty (never pre-selected as primary)
    const catA = screen.getByLabelText(`引文 ${EV_A} 证据类别`) as HTMLSelectElement;
    const catB = screen.getByLabelText(`引文 ${EV_B} 证据类别`) as HTMLSelectElement;
    expect(catA.value).toBe("");
    expect(catB.value).toBe("");
    expect(screen.getByRole("button", { name: "保存研读卡" })).toBeDisabled();

    await user.selectOptions(catA, "primary");
    await user.selectOptions(catB, "translation");
    await user.click(screen.getByRole("button", { name: "保存研读卡" }));

    expect(save).toHaveBeenCalledTimes(1);
    const [op, payload] = save.mock.calls[0]!;
    expect(op).toBe("readingSave");
    expect(payload).not.toHaveProperty("validated");
    expect(payload).not.toHaveProperty("status");
    expect(payload).not.toHaveProperty("review");
    expect(payload.categories).toEqual({ [EV_A]: "primary", [EV_B]: "translation" });
  });

  it("retains form draft on failed save (409) and allows revising only the latest card", async () => {
    const user = userEvent.setup();
    const save = vi.fn().mockResolvedValue(false);
    const oldCard = makeCard({ id: "oldcard1", state: "stale", refuseReasons: ["已有新版研读卡"] });
    const newCard = makeCard({ id: "newcard2", previous: "oldcard1", state: "eligible", refuseReasons: [], gaps: [] });
    const desk = makeDesk({ cards: [oldCard, newCard], saveImpl: save });
    render(<ReadingCardDesk {...desk} />);

    // Old card disables revision
    await user.click(screen.getByRole("option", { name: /oldcard1/ }));
    expect(screen.getByRole("button", { name: "基于此卡修订" })).toBeDisabled();

    // Newest card enables revision and keeps draft on failed save
    await user.click(screen.getByRole("option", { name: /newcard2/ }));
    expect(screen.getByText(/可探索对照 \(eligible\)/)).toBeInTheDocument();
    expect(screen.getAllByText(/validated: false/).length).toBeGreaterThanOrEqual(2);
    await user.click(screen.getByRole("button", { name: "基于此卡修订" }));

    fireEvent.change(screen.getByLabelText("适用范围"), { target: { value: "修订后范围说明" } });
    await user.click(screen.getByRole("button", { name: "保存新版研读卡" }));

    expect(save).toHaveBeenCalledWith(
      "readingSave",
      expect.objectContaining({ previous: "newcard2", scope: "修订后范围说明" }),
    );
    expect(screen.getByText(/保存未成功 · 已保留本地草稿/)).toBeInTheDocument();
    expect(screen.getByLabelText("适用范围")).toHaveValue("修订后范围说明");
  });

  it("renders frozen warnings, read-only methodCheck (enforcedMethodIds), and contextPreview with zero send buttons", async () => {
    const user = userEvent.setup();
    vi.mocked(act).mockImplementation(async (_s, op) => {
      if (op === "methodCheck") {
        return {
          allowed: false,
          methodId: "M07",
          enforcedMethodIds: ["M07"],
          activeMethodIds: ["baseline", "M07"],
          academicReview: "blocked",
          status: "experimental",
          validated: false,
          mandatoryRules: ["B01"],
          refuseReasons: ["历史快照只能回查"],
          limits: [],
        };
      }
      return {
        schemaVersion: 1,
        projectId: "p1",
        revision: 4,
        permissionProfile: "local-only",
        role: "主研",
        methodCheck: {} as never,
        cacheKey: "abc123def4567890",
        tokenEstimate: 320,
        maxTokens: 7500,
        omitted: [],
        layerCounts: { C3_claims: 2, C4_passages: 2 },
        text: "experimentalReading context block",
      };
    });
    const desk = makeDesk({ cards: [makeCard()] });
    render(<ReadingCardDesk {...desk} />);

    expect(screen.getByText(/历史冻结快照只能回查/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "本地 M07 门禁检查" }));
    expect(await screen.findByText(/enforcedMethodIds/)).toBeInTheDocument();
    expect(screen.getByText(/academicReview: blocked/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "本地上下文预览" }));
    expect(await screen.findByText("experimentalReading context block")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /发送到模型|调用模型/ })).not.toBeInTheDocument();
  });

  it("issues single readingSearch write, displays incomplete/noMatchInScope accurately, and guards readingExtract", async () => {
    const user = userEvent.setup();
    const hit: ReadingCandidateHit = {
      doc: "docA",
      title: "甲本",
      edition: "版A",
      hash: "h1",
      original: "o1",
      bodyHash: "b1",
      start: 4,
      quote: "另有拓片与刻痕互证。",
      line: 2,
      score: 21,
      matched: ["刻痕", "拓片"],
      newText: true,
    };
    const saveWithResult = vi.fn().mockResolvedValue({
      readingCandidates: { searchId: "srch1", hits: [hit] },
    });
    const confirmAction = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
    const save = vi.fn().mockResolvedValue(false);

    const card = makeCard();
    const searchCandidates: ReadingSearchRecord = {
      id: "srch1",
      cardId: card.id,
      claimId: "c1",
      revision: 5,
      terms: ["刻痕", "拓片"],
      scope: [],
      scopeHash: "sh1",
      unavailable: ["docMissing"],
      complete: false,
      verifiedDocs: 1,
      matchedVersions: 1,
      algorithm: "exact-window/1",
      outcome: "candidates",
      results: [{ ...hit, digest: "dg1" }],
    };
    const searchNoMatch: ReadingSearchRecord = {
      ...searchCandidates,
      id: "srch2",
      unavailable: [],
      complete: true,
      outcome: "noMatchInScope",
      results: [],
    };
    const desk = makeDesk({
      cards: [card],
      searches: [searchNoMatch, searchCandidates],
      saveWithResultImpl: saveWithResult,
      confirmImpl: confirmAction,
      saveImpl: save,
    });
    render(<ReadingCardDesk {...desk} />);

    await user.click(screen.getByRole("tab", { name: /馆藏补证检索/ }));
    expect(screen.getByText(/范围不完整 \(complete=false\)/)).toBeInTheDocument();
    expect(screen.getByText(/docMissing/)).toBeInTheDocument();
    expect(screen.getByText(/绝不等于原文缺席/)).toBeInTheDocument();

    // Single write request for readingSearch
    await user.click(screen.getByRole("button", { name: "按反证缺口检索馆藏" }));
    expect(saveWithResult).toHaveBeenCalledTimes(1);
    expect(saveWithResult).toHaveBeenCalledWith("readingSearch", {
      cardId: card.id,
      claimId: "c1",
    });

    // Reject confirmation -> no readingExtract call
    await user.click(await screen.findByRole("button", { name: "确认导入版本并摘录" }));
    expect(confirmAction).toHaveBeenCalledTimes(1);
    expect(save).not.toHaveBeenCalled();

    // Accept confirmation -> passes exact unmodified hit; failed extract shows no copy-paste fallback
    await user.click(screen.getByRole("button", { name: "确认导入版本并摘录" }));
    expect(save).toHaveBeenCalledWith("readingExtract", {
      searchId: "srch1",
      index: 0,
      hit,
    });
    expect(await screen.findByText(/严禁降级为手工复制粘贴/)).toBeInTheDocument();
  });

  it("clears selected card and one-shot candidates after history restore", () => {
    const desk = makeDesk({ cards: [makeCard()] });
    const view = render(<ReadingCardDesk {...desk} />);
    expect(screen.getByText(/card1111/)).toBeInTheDocument();

    view.rerender(<ReadingCardDesk {...makeDesk({ cards: [], searches: [] })} />);
    expect(screen.getByText(/暂无研读卡/)).toBeInTheDocument();
    expect(screen.queryByText(/card1111/)).not.toBeInTheDocument();
  });
});
