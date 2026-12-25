import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import type { Desk } from "../ResearchBar";
import { ResearchQueue } from "../Queue";

it("matches local metadata, then resumes an accepted proposal without issuing a model request", async () => {
  const user = userEvent.setup();
  const save = vi.fn().mockResolvedValue(true);
  const queue = {
    id: "parent", question: "版本如何变化？", refs: ["e1"], cursor: 0,
    steps: [{
      role: "主研", status: "review", result: 0,
      suggestion: {
        summary: "核实年代", queries: ["手稿"],
        experts: [{ role: "校勘", brief: "【文本史】核对年代" }],
      },
    }],
  };
  const work = {
    calls: [], queue, completedQueues: [], roles: { 主研: "local", 校勘: "local", 审稿: "local" },
    discussion: [{ text: "原始回答" }],
  };
  const desk = {
    save, home: { roles: Object.keys(work.roles), catalog: [{ title: "早期手稿", id: "book" }] },
    s: {
      project: { id: "p", question: queue.question }, run: { phase: "Running", revision: 5 },
      sources: [{ id: "s" }], evidence: [{ id: "e1", status: "matched", quote: "引文" }], work,
    },
  } as unknown as Desk;
  const view = render(<ResearchQueue {...desk} />);
  expect(screen.getByText(/早期手稿/)).toBeInTheDocument();
  expect(save).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "手稿" }));
  expect(save).toHaveBeenCalledWith("search", { phrase: "手稿" });
  await user.click(screen.getByRole("button", { name: /采纳建议，结束/ }));
  expect(save).toHaveBeenLastCalledWith("decide", { decision: "replan" });
  view.rerender(<ResearchQueue {...desk} s={{ ...desk.s, work: { ...desk.s.work!, queue: null } }} />);
  expect(screen.getByDisplayValue("【文本史】核对年代")).toBeInTheDocument();
  expect(screen.getAllByLabelText("研究角色")).toHaveLength(3);
  await user.click(screen.getByRole("button", { name: "保存研究队列" }));
  expect(save).toHaveBeenLastCalledWith("plan", expect.objectContaining({ parent: "parent", refs: ["e1"] }));
  expect(save).toHaveBeenCalledTimes(3);
});
