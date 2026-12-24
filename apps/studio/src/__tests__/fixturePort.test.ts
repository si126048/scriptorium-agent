import { describe, expect, it } from "vitest";
import { createFixtureAdapter } from "../adapters/fixturePort";
import { isExact } from "../contracts/studio-contract";

describe("FixtureStudioPort", () => {
  it("transitions Paused (v2) -> Running (v3) -> Paused (v4) and appends exactly 2 events", async () => {
    const { port } = createFixtureAdapter();
    const initial = await port.load("demo-project");
    expect(initial.run.phase).toBe("Paused");
    expect(initial.run.revision).toBe(2);
    expect(initial.events).toHaveLength(2);

    const r1 = await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 2,
      commandId: "cmd-resume-1",
      kind: "Resume",
    });
    expect(r1.ok).toBe(true);
    if (!r1.ok) return;
    expect(r1.applied).toBe(true);
    expect(r1.snapshot.run.phase).toBe("Running");
    expect(r1.snapshot.run.revision).toBe(3);
    expect(r1.snapshot.events).toHaveLength(3);

    const r2 = await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 3,
      commandId: "cmd-pause-1",
      kind: "Pause",
    });
    expect(r2.ok).toBe(true);
    if (!r2.ok) return;
    expect(r2.applied).toBe(true);
    expect(r2.snapshot.run.phase).toBe("Paused");
    expect(r2.snapshot.run.revision).toBe(4);
    expect(r2.snapshot.events).toHaveLength(4);
  });

  it("handles idempotent retry with same commandId and identical payload", async () => {
    const { port } = createFixtureAdapter();
    const cmd = {
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 2,
      commandId: "idem-1",
      kind: "Resume" as const,
    };

    const first = await port.send(cmd);
    const second = await port.send(cmd);

    expect(first.ok && first.applied).toBe(true);
    expect(second.ok).toBe(true);
    if (!second.ok) return;
    expect(second.applied).toBe(false);
    expect(second.snapshot.run.revision).toBe(3);
    expect(second.snapshot.events).toHaveLength(3);
  });

  it("returns CONFLICT when reusing commandId with different content", async () => {
    const { port } = createFixtureAdapter();
    await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 2,
      commandId: "shared-id",
      kind: "Resume",
    });

    const clash = await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 2,
      commandId: "shared-id",
      kind: "Pause",
    });
    expect(clash).toEqual({ ok: false, code: "CONFLICT" });
  });

  it("returns CONFLICT on stale expectedRevision", async () => {
    const { port } = createFixtureAdapter();
    const reply = await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 1,
      commandId: "stale-rev",
      kind: "Resume",
    });
    expect(reply).toEqual({ ok: false, code: "CONFLICT" });
  });

  it("rejects invalid phase transitions including InFlight, NeedsReview, and Finished", async () => {
    const { port, controller } = createFixtureAdapter();

    // Paused cannot Pause
    const badPause = await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 2,
      commandId: "bad-pause",
      kind: "Pause",
    });
    expect(badPause).toEqual({ ok: false, code: "INVALID_STATE" });

    for (const scenario of [
      "in-flight",
      "needs-review",
      "finished-unreviewed",
    ] as const) {
      const snap = controller.setScenario(scenario);
      const reply = await port.send({
        projectId: snap.project.id,
        runId: snap.run.id,
        expectedRevision: snap.run.revision,
        commandId: `invalid-${scenario}`,
        kind: "Resume",
      });
      expect(reply).toEqual({ ok: false, code: "INVALID_STATE" });
    }
  });

  it("revises source B without altering run.revision or source A, and resetDemo restores", async () => {
    const { port, controller } = createFixtureAdapter();
    const revised = controller.reviseSourceB();

    // run.revision is decoupled from source.revision
    expect(revised.run.revision).toBe(2);

    const srcA = revised.sources.find((s) => s.id === "src-a")!;
    const srcB = revised.sources.find((s) => s.id === "src-b")!;
    const evA = revised.evidence.find((e) => e.id === "ev-a")!;
    const evB = revised.evidence.find((e) => e.id === "ev-b")!;
    const claim = revised.claims[0]!;

    expect(srcA.revision).toBe(1);
    expect(srcB.revision).toBe(2);
    expect(isExact(srcA, evA)).toBe(true);
    expect(evB.status).toBe("stale");
    expect(isExact(srcB, evB)).toBe(false);
    expect(claim.status).toBe("stale");

    controller.resetDemo();
    const restored = await port.load("demo-project");
    expect(restored.sources.find((s) => s.id === "src-b")!.revision).toBe(1);
    expect(restored.evidence.find((e) => e.id === "ev-b")!.status).toBe(
      "matched"
    );
    expect(restored.claims[0]!.status).toBe("pending");
  });

  it("fails explicitly when offline and supports one-shot fault injection", async () => {
    const { port, controller } = createFixtureAdapter();
    controller.setOffline(true);

    await expect(port.load("demo-project")).rejects.toThrow(/断开/);
    const offlineSend = await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 2,
      commandId: "off-1",
      kind: "Resume",
    });
    expect(offlineSend).toEqual({ ok: false, code: "OFFLINE" });

    controller.setOffline(false);
    controller.queueNextCommandError("DENIED");
    const denied = await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 2,
      commandId: "denied-1",
      kind: "Resume",
    });
    expect(denied).toEqual({ ok: false, code: "DENIED" });

    // Next command succeeds once one-shot fault is consumed
    const okReply = await port.send({
      projectId: "demo-project",
      runId: "demo-run",
      expectedRevision: 2,
      commandId: "ok-after-denied",
      kind: "Resume",
    });
    expect(okReply.ok).toBe(true);
  });
});
