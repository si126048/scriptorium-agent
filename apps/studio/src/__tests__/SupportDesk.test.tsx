import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ParagraphSupport, SupportDesk, type SupportReport } from "../SupportDesk";
import { ResearchBar } from "../ResearchBar";
import type { Snapshot } from "../contracts/studio-contract";
import type { Home } from "../adapters/runtime";

const EV_A = "1111222233334444";
const EV_B = "5555666677778888";

function makeSnapshot(support: SupportReport, opts?: { noClaims?: boolean }): Snapshot {
  return {
    schemaVersion: 1,
    mode: "runtime",
    project: { id: "p1", name: "Support Test", question: "Test question?" },
    sources: [
      {
        id: "s1",
        projectId: "p1",
        title: "甲本",
        edition: "1845 稿本",
        language: "zh",
        locator: "本地快照",
        text: "🌿三道刻痕。另一处两道。",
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
        quote: "🌿三道刻痕。",
        status: "matched",
        line: 1,
      },
      {
        id: EV_B,
        sourceId: "s1",
        sourceRevision: 1,
        start: 6,
        end: 12,
        quote: "另一处两道。",
        status: "matched",
        line: 2,
      },
    ],
    claims: opts?.noClaims
      ? []
      : [
          {
            id: "c1",
            text: "仅就甲本可读到三道刻痕。",
            evidenceIds: [EV_A],
            objection: "可能有缺失",
            reply: "限甲本",
            author: "AuthorOne",
            state: "resolved",
            status: "pending",
          },
        ],
    run: {
      id: "p1",
      revision: 5,
      phase: "Running",
      spentMicros: 0,
      currency: "CNY",
      budgetMicros: 0,
    },
    events: [],
    work: {
      support,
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
      method: "对读",
      discussion: [],
      drafts: { zh: "", en: "" },
      titles: { zh: "", en: "" },
      approved: null,
      reviews: {},
      roles: {},
      roleProfiles: {},
      profiles: {},
      calls: [
        {
          id: "call-1",
          provider: "mock",
          model: "mock-m",
          role: "主研",
          state: "returned",
          completion: "complete",
          refs: [EV_A],
          cost: 0,
          limit: 0,
        },
      ],
    },
  } as unknown as Snapshot;
}

describe("SupportDesk", () => {
  it("renders empty state when there are no claims and handles Unicode emoji span on propose", async () => {
    const emptySave = vi.fn().mockResolvedValue(true);
    const { rerender } = render(
      <SupportDesk
        s={makeSnapshot({ covered: 0, total: 0, items: [], history: [], issues: [] }, { noClaims: true })}
        save={emptySave}
      />,
    );
    expect(screen.getByText(/暂无待判定主张/)).toBeInTheDocument();

    const user = userEvent.setup();
    const save = vi.fn().mockResolvedValue(true);
    rerender(
      <SupportDesk
        s={makeSnapshot({
          covered: 0,
          total: 1,
          items: [{ claim: "c1", evidence: EV_A, relation: "unassessed", state: "unassessed" }],
          history: [],
          issues: [{ claim: "c1", evidence: EV_A, message: "证据关系待复核" }],
        })}
        save={save}
      />,
    );

    await user.click(screen.getByText(/未判定/));
    // "🌿三道刻痕。" has 6 Unicode code points (emoji is 1 code point, not 2 UTF-16 units)
    expect(screen.getByText(/码点共 6/)).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("证据关系"), "supports");
    await user.selectOptions(screen.getByLabelText("主张类型"), "paraphrase");
    await user.selectOptions(screen.getByLabelText("判定来源"), "call-1");
    await user.type(screen.getByPlaceholderText("提出或记录人姓名"), "ProposerA");
    await user.type(screen.getByPlaceholderText("说明该段原文与主张之间的关系"), "字面一致");
    await user.click(screen.getByRole("button", { name: "提出判定" }));

    expect(save).toHaveBeenCalledWith("supportPropose", expect.objectContaining({
      claim: "c1",
      evidence: EV_A,
      relation: "supports",
      claimType: "paraphrase",
      call: "call-1",
      span: [0, 6],
    }));
  });

  it("blocks self-review for claim author and human proposer and keeps input on 409 failure", async () => {
    const user = userEvent.setup();
    const save = vi.fn().mockResolvedValue(false);
    render(
      <SupportDesk
        s={makeSnapshot({
          covered: 0,
          total: 1,
          items: [
            {
              id: "sa1",
              claim: "c1",
              evidence: EV_A,
              relation: "supports",
              claimType: "paraphrase",
              state: "proposed",
              rationale: "test",
              assessor: { kind: "human", id: "ProposerA" },
              revision: 4,
            },
          ],
          history: [],
          issues: [{ claim: "c1", evidence: EV_A, message: "证据关系待复核" }],
        })}
        save={save}
      />,
    );

    await user.click(screen.getByText(/支持 · 待复核/));
    const reviewerInput = screen.getByPlaceholderText("独立复核人姓名");
    const submitBtn = screen.getByRole("button", { name: "提交独立复核" });

    // Claim author self-review blocked
    fireEvent.change(reviewerInput, { target: { value: "authorone" } });
    expect(screen.getByText(/主张或关联章节作者不能自行确认/)).toBeInTheDocument();
    expect(submitBtn).toBeDisabled();

    // Human proposer self-review blocked
    fireEvent.change(reviewerInput, { target: { value: "proposerａ" } });
    expect(screen.getByText(/判定提出者不能自行复核/)).toBeInTheDocument();
    expect(submitBtn).toBeDisabled();

    // Independent reviewer fails with 409 -> input preserved & banner visible
    fireEvent.change(reviewerInput, { target: { value: "CheckerB" } });
    await user.type(screen.getByPlaceholderText("复核依据及限制"), "保留草稿依据");
    await user.selectOptions(screen.getByLabelText("复核结论"), "confirmed");
    expect(submitBtn).toBeEnabled();
    await user.click(submitBtn);

    expect(screen.getByText(/保存未成功/)).toBeInTheDocument();
    expect(reviewerInput).toHaveValue("CheckerB");
    expect(screen.getByPlaceholderText("复核依据及限制")).toHaveValue("保留草稿依据");
  });

  it("handles counter-evidence response, hides re-propose while pending, renders history and ParagraphSupport", async () => {
    const user = userEvent.setup();
    const save = vi.fn().mockResolvedValue(true);
    const snap = makeSnapshot({
      covered: 1,
      total: 1,
      items: [
        {
          id: "sa-sup",
          claim: "c1",
          evidence: EV_A,
          relation: "supports",
          claimType: "paraphrase",
          state: "confirmed",
          rationale: "支持",
          reviewedBy: "CheckerB",
          reviewNote: "ok",
          revision: 3,
        },
        {
          id: "sa-wk",
          claim: "c1",
          evidence: EV_B,
          relation: "weakens",
          claimType: "inference",
          state: "confirmed",
          rationale: "反证",
          reviewedBy: "CheckerB",
          reviewNote: "counter ok",
          revision: 4,
        },
      ],
      history: [
        {
          id: "sa-old",
          claim: "c1",
          evidence: EV_A,
          relation: "supports",
          state: "stale",
          rationale: "旧判定",
          revision: 2,
        },
      ],
      issues: [{ claim: "c1", evidence: EV_B, message: "反证缺少回应或保留分歧记录" }],
    });

    render(
      <>
        <ParagraphSupport s={snap} claims={["c1"]} refs={[EV_A, EV_B]} />
        <SupportDesk s={snap} save={save} />
      </>,
    );

    expect(screen.getByLabelText("段落证据判定")).toHaveTextContent("支持 · 已确认");
    expect(screen.getByText("历史判定 · 1")).toBeInTheDocument();

    await user.click(screen.getByText("削弱 · 已确认"));
    const weakensCard = screen.getByText("削弱 · 已确认").closest("details")!;
    expect(weakensCard.textContent).not.toContain("重新判定并保留历史");
    await user.selectOptions(screen.getByLabelText("反证处理"), "preserved");
    await user.type(screen.getByPlaceholderText("回应人姓名"), "Researcher");
    await user.type(screen.getByPlaceholderText("回应或保留分歧的理由"), "限甲本范围");
    await user.click(screen.getByRole("button", { name: "记录反证处理" }));

    expect(save).toHaveBeenCalledWith("supportRespond", {
      id: "sa-wk",
      decision: "preserved",
      name: "Researcher",
      note: "限甲本范围",
    });
  });

  it("collapses experimental modules by default in ResearchBar rail", async () => {
    const user = userEvent.setup();
    const home: Home = { projects: [], catalog: [], roles: ["主研"], providers: {} };
    const snap = makeSnapshot({ covered: 0, total: 1, items: [], history: [], issues: [] });
    render(
      <ResearchBar
        snapshot={snap}
        home={home}
        onHome={vi.fn()}
        onChange={vi.fn()}
        onLocate={vi.fn()}
        locked={false}
        onBusy={vi.fn()}
      />,
    );

    // Top bar excludes experimental modules
    expect(screen.queryByRole("button", { name: "研究图谱" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "形式化推理" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "科研图形" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "证据与论证" }));
    const details = document.querySelector("details.rt-rail-experimental") as HTMLDetailsElement;
    expect(details).not.toBeNull();
    expect(details.open).toBe(false);

    await user.click(screen.getByText(/实验模块 · 默认收起/));
    expect(details.open).toBe(true);
    expect(details.textContent).toContain("形式化推理");
    expect(details.textContent).toContain("研究图谱");
    expect(details.textContent).toContain("科研图形");
  });

  it("filters assessments by status and toggles expand-all / collapse-all", async () => {
    const user = userEvent.setup();
    render(
      <SupportDesk
        s={makeSnapshot({
          covered: 1,
          total: 1,
          items: [
            {
              id: "sa-conf",
              claim: "c1",
              evidence: EV_A,
              relation: "supports",
              claimType: "paraphrase",
              state: "confirmed",
              rationale: "支持项",
              reviewedBy: "CheckerB",
              reviewNote: "ok",
              revision: 2,
            },
            {
              id: "sa-wk-open",
              claim: "c1",
              evidence: EV_B,
              relation: "weakens",
              claimType: "inference",
              state: "proposed",
              rationale: "待回应反证项",
              assessor: { kind: "human", id: "ProposerA" },
              revision: 3,
            },
          ],
          history: [],
          issues: [],
        })}
        save={vi.fn().mockResolvedValue(true)}
      />,
    );

    const toolbar = screen.getByRole("toolbar", { name: "判定筛选" });
    expect(toolbar.textContent).toContain("全部2");
    expect(toolbar.textContent).toContain("待复核1");
    expect(toolbar.textContent).toContain("反证待处理1");
    expect(toolbar.textContent).toContain("已确认1");

    await user.click(screen.getByRole("button", { name: /反证待处理/ }));
    expect(screen.queryByText("支持 · 已确认")).not.toBeInTheDocument();
    expect(screen.getByText("削弱 · 待复核")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /已确认/ }));
    expect(screen.getByText("支持 · 已确认")).toBeInTheDocument();
    expect(screen.queryByText("削弱 · 待复核")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^全部/ }));
    await user.click(screen.getByRole("button", { name: "展开全部" }));
    const openDetails = document.querySelectorAll("details.sd-decision[open]");
    expect(openDetails.length).toBe(2);

    await user.click(screen.getByRole("button", { name: "收起全部" }));
    expect(document.querySelectorAll("details.sd-decision[open]").length).toBe(0);
  });
});
