import { describe, expect, it } from "vitest";
import demoJson from "../fixtures/studio-demo.json";
import type { Evidence, Snapshot, Source } from "../contracts/studio-contract";
import { isExact } from "../contracts/studio-contract";
import {
  evaluateEvidence,
  formatPageMeta,
  sliceSourceForEvidence,
} from "../domain/evidence";

const demo = demoJson as Snapshot;

describe("evidence Unicode code-point slicing and validation", () => {
  it("handles leading emoji surrogate pairs without UTF-16 offset drift", () => {
    const srcA = demo.sources.find((s) => s.id === "src-a")!;
    const srcB = demo.sources.find((s) => s.id === "src-b")!;
    const evA = demo.evidence.find((e) => e.id === "ev-a")!;
    const evB = demo.evidence.find((e) => e.id === "ev-b")!;

    // Verify UTF-16 slice would be wrong (confirming why Array.from is essential).
    expect(srcA.text.slice(evA.start, evA.end)).not.toBe("三道刻痕");

    // Verify contract isExact and code-point slice are exact.
    expect(isExact(srcA, evA)).toBe(true);
    expect(isExact(srcB, evB)).toBe(true);

    const sliceA = sliceSourceForEvidence(srcA, evA);
    const sliceB = sliceSourceForEvidence(srcB, evB);

    expect(sliceA?.match).toBe("三道刻痕");
    expect(sliceB?.match).toBe("两道刻痕");
    expect(sliceA!.before + sliceA!.match + sliceA!.after).toBe(srcA.text);
    expect(sliceB!.before + sliceB!.match + sliceB!.after).toBe(srcB.text);
  });

  it("never trims or normalizes whitespace/newlines in source.text", () => {
    const source: Source = {
      id: "src-ws",
      title: "空白测试",
      edition: "甲",
      language: "zh",
      locator: "第一节",
      text: "  🌿\r\n原句  ",
      revision: 1,
      printedPage: null,
      filePage: 1,
      review: "pending",
    };
    const ev: Evidence = {
      id: "ev-ws",
      sourceId: "src-ws",
      sourceRevision: 1,
      start: 5,
      end: 7,
      quote: "原句",
      status: "matched",
    };

    const slice = sliceSourceForEvidence(source, ev);
    expect(slice).toEqual({
      before: "  🌿\r\n",
      match: "原句",
      after: "  ",
    });
  });

  it("returns stale and refuses to guess when source revision changes", () => {
    const srcB = demo.sources.find((s) => s.id === "src-b")!;
    const evB = demo.evidence.find((e) => e.id === "ev-b")!;

    // Quote "两道刻痕" still exists verbatim in text, just shifted forward.
    const revisedB: Source = {
      ...srcB,
      revision: 2,
      text: `🌿 【新增】${srcB.text.slice("🌿 ".length)}`,
    };

    expect(revisedB.text.includes(evB.quote)).toBe(true);
    const evaluation = evaluateEvidence([revisedB], evB);
    expect(evaluation.verdict).toBe("stale");
    expect(evaluation.canLocate).toBe(false);
    expect(sliceSourceForEvidence(revisedB, evB)).toBeNull();
  });

  it("returns missing when source does not exist or evidence is marked missing", () => {
    const evB = demo.evidence.find((e) => e.id === "ev-b")!;
    expect(evaluateEvidence([], evB).verdict).toBe("missing");

    const srcB = demo.sources.find((s) => s.id === "src-b")!;
    const missingEv: Evidence = { ...evB, status: "missing" };
    const evaluation = evaluateEvidence([srcB], missingEv);
    expect(evaluation.verdict).toBe("missing");
    expect(evaluation.canLocate).toBe(false);
  });

  it("returns invalid when quote mismatches or indices are out of bounds", () => {
    const srcA = demo.sources.find((s) => s.id === "src-a")!;
    const wrongQuote: Evidence = {
      ...demo.evidence[0]!,
      quote: "四道刻痕",
    };
    expect(evaluateEvidence([srcA], wrongQuote).verdict).toBe("invalid");

    const outOfRange: Evidence = {
      ...demo.evidence[0]!,
      start: 0,
      end: 999,
    };
    expect(evaluateEvidence([srcA], outOfRange).verdict).toBe("invalid");
  });

  it("separates filePage and printedPage and labels null printedPage as 未核定", () => {
    const srcA = demo.sources.find((s) => s.id === "src-a")!;
    expect(formatPageMeta(srcA)).toEqual({
      filePageLabel: "文件页 3",
      printedPageLabel: "未核定",
    });

    const withPrinted: Source = {
      ...srcA,
      filePage: null,
      printedPage: "12a",
    };
    expect(formatPageMeta(withPrinted)).toEqual({
      filePageLabel: "未标注",
      printedPageLabel: "印刷页 12a",
    });
  });
});
