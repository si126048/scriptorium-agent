import { describe, expect, it, beforeEach, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { ContrastToggle } from "../components/ContrastToggle";

describe("ContrastToggle", () => {
  beforeEach(() => {
    window.localStorage.clear();
    delete document.documentElement.dataset.theme;
  });

  it("toggles between gallery and obsidian themes and persists selection", () => {
    vi.useFakeTimers();
    try {
      render(<ContrastToggle />);
      const btn = screen.getByTestId("contrast-toggle-btn");
      expect(btn).toHaveAttribute("aria-pressed", "false");
      expect(document.documentElement.dataset.theme).toBe("gallery");

      act(() => {
        fireEvent.click(btn);
        vi.advanceTimersByTime(160);
      });

      expect(document.documentElement.dataset.theme).toBe("obsidian");
      expect(window.localStorage.getItem("scriptorium.contrastTheme")).toBe("obsidian");
      expect(btn).toHaveAttribute("aria-pressed", "true");
    } finally {
      vi.useRealTimers();
    }
  });
});
