import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createFixtureAdapter } from "../adapters/fixturePort";
import { StudioPortProvider } from "../adapters/studioPortContext";
import { App } from "../App";
import type { StudioPort } from "../contracts/studio-contract";

function renderApp(latencyMs = 0) {
  const bundle = createFixtureAdapter({ latencyMs });
  render(
    <StudioPortProvider port={bundle.port} fixtureController={bundle.controller}>
      <App />
    </StudioPortProvider>
  );
  return bundle;
}

describe("Scriptorium Studio App", () => {
  it("loads project with fixture badge, paused status, unknown cost, budget and unverified printed page", async () => {
    renderApp();

    expect(
      await screen.findByRole("heading", { name: "桥东札记校读" })
    ).toBeInTheDocument();
    expect(screen.getByTestId("mode-badge")).toHaveTextContent("模拟数据");
    expect(screen.getByTestId("run-phase-badge")).toHaveTextContent("已暂停");
    expect(screen.getByTestId("spent-label")).toHaveTextContent("费用未知");
    expect(screen.getByTestId("budget-label")).toHaveTextContent("¥1.00");
    expect(screen.getByTestId("printed-page-src-a")).toHaveTextContent(
      "未核定"
    );
    expect(screen.getByTestId("printed-page-src-b")).toHaveTextContent(
      "未核定"
    );
  });

  it("locates and highlights exact Unicode code-point quotes with visible text marker", async () => {
    const user = userEvent.setup();
    renderApp();

    await screen.findByRole("heading", { name: "桥东札记校读" });

    await user.click(screen.getByTestId("locate-evidence-ev-a"));
    const highlightA = screen.getByTestId("evidence-highlight-ev-a");
    expect(highlightA).toHaveTextContent("引文命中 · 甲稿");
    expect(screen.getByTestId("evidence-match-text-ev-a")).toHaveTextContent(
      "三道刻痕"
    );

    await user.click(screen.getByTestId("locate-evidence-ev-b"));
    const highlightB = screen.getByTestId("evidence-highlight-ev-b");
    expect(highlightB).toHaveTextContent("引文命中 · 乙稿");
    expect(screen.getByTestId("evidence-match-text-ev-b")).toHaveTextContent(
      "两道刻痕"
    );
  });

  it("marks B evidence and claim stale on reviseSourceB while keeping A locatable, and restores on reset", async () => {
    const user = userEvent.setup();
    renderApp();
    await screen.findByRole("heading", { name: "桥东札记校读" });

    await user.click(screen.getByTestId("demo-controls-trigger"));
    await user.click(screen.getByTestId("demo-revise-b-btn"));

    expect(screen.getByTestId("claim-status-c1")).toHaveTextContent("需复核");
    expect(screen.getByTestId("evidence-status-ev-b")).toHaveTextContent(
      "需复核"
    );
    expect(screen.getByTestId("locate-evidence-ev-b")).toBeDisabled();
    expect(screen.getByTestId("locate-evidence-ev-a")).toBeEnabled();

    await user.click(screen.getByTestId("locate-evidence-ev-a"));
    expect(screen.getByTestId("evidence-match-text-ev-a")).toHaveTextContent(
      "三道刻痕"
    );

    await user.click(screen.getByTestId("demo-controls-trigger"));
    await user.click(screen.getByTestId("demo-reset-btn"));
    expect(screen.getByTestId("claim-status-c1")).toHaveTextContent(
      "待人工核对"
    );
    expect(screen.getByTestId("locate-evidence-ev-b")).toBeEnabled();
  });

  it("prevents duplicate commands on rapid double-click and advances v2 -> v3 -> v4", async () => {
    const user = userEvent.setup();
    const { port, controller } = createFixtureAdapter({ latencyMs: 0 });
    const sendSpy = vi.spyOn(port, "send");

    render(
      <StudioPortProvider port={port} fixtureController={controller}>
        <App />
      </StudioPortProvider>
    );

    await screen.findByRole("heading", { name: "桥东札记校读" });

    const btn = screen.getByTestId("run-command-btn");
    // Fire two clicks back-to-back before awaiting state update
    await user.click(btn);
    expect(await screen.findByTestId("run-phase-badge")).toHaveTextContent(
      "运行中"
    );
    expect(screen.getByTestId("run-revision")).toHaveTextContent("v3");

    await user.click(screen.getByTestId("run-command-btn"));
    expect(await screen.findByTestId("run-phase-badge")).toHaveTextContent(
      "已暂停"
    );
    expect(screen.getByTestId("run-revision")).toHaveTextContent("v4");

    expect(sendSpy).toHaveBeenCalledTimes(2);
    await user.click(screen.getByTestId("toggle-events-btn"));
    expect(screen.getByTestId("event-row-3")).toBeInTheDocument();
    expect(screen.getByTestId("event-row-4")).toBeInTheDocument();
  });

  it("shows explicit offline error and never falls back to demo data when port fails", async () => {
    const failingPort: StudioPort = {
      load: vi.fn().mockRejectedValue(new Error("后端端口未连接")),
      send: vi.fn().mockResolvedValue({ ok: false, code: "OFFLINE" }),
    };

    render(
      <StudioPortProvider port={failingPort}>
        <App />
      </StudioPortProvider>
    );

    expect(await screen.findByTestId("offline-screen")).toBeInTheDocument();
    expect(screen.getByText(/后端端口未连接/)).toBeInTheDocument();
    expect(screen.queryByText("桥东札记校读")).not.toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByTestId("retry-load-btn")).toBeEnabled();
    });
  });

  it("renders zero cost and unknown currency cleanly without guessing currency symbol", async () => {
    const user = userEvent.setup();
    renderApp();
    await screen.findByRole("heading", { name: "桥东札记校读" });

    await user.click(screen.getByTestId("demo-controls-trigger"));
    await user.click(
      screen.getByTestId("demo-scenario-zero-cost-unknown-currency")
    );

    expect(screen.getByTestId("spent-label")).toHaveTextContent(
      "0.00（币种未指定）"
    );
    expect(screen.getByTestId("budget-label")).toHaveTextContent(
      "0.50（币种未指定）"
    );
  });
});
