import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ConfirmDialog } from "../components/ConfirmDialog";

describe("ConfirmDialog", () => {
  it("renders accessible alertdialog and fires confirm/cancel handlers", () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    render(
      <ConfirmDialog
        open
        title="撤销此条引文？"
        message="关联主张将标记为失效。"
        confirmLabel="确认撤销"
        tone="danger"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );

    const dialog = screen.getByRole("alertdialog", { hidden: true });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(screen.getByText("撤销此条引文？")).toBeInTheDocument();
    expect(screen.getByText("关联主张将标记为失效。")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "确认撤销", hidden: true }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "取消", hidden: true }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("invokes onCancel on dialog cancel event (Escape)", () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    render(
      <ConfirmDialog
        open
        title="恢复版本？"
        message="将新建修订记录。"
        confirmLabel="确认恢复"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );

    const dialog = screen.getByRole("alertdialog", { hidden: true });
    fireEvent(dialog, new Event("cancel", { cancelable: true }));
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onConfirm).not.toHaveBeenCalled();
  });
});
