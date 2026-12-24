import { useEffect, useId, useRef } from "react";
import { AlertTriangle, HelpCircle } from "lucide-react";

export interface ConfirmOptions {
  title: string;
  message: string;
  confirmLabel: string;
  cancelLabel?: string;
  tone?: "primary" | "danger";
}

interface ConfirmDialogProps extends ConfirmOptions {
  open: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  cancelLabel = "取消",
  tone = "primary",
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const confirmBtnRef = useRef<HTMLButtonElement>(null);
  const cancelBtnRef = useRef<HTMLButtonElement>(null);
  const returnFocusRef = useRef<HTMLElement | null>(null);
  const titleId = useId();
  const descId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;

    if (open) {
      returnFocusRef.current =
        document.activeElement instanceof HTMLElement
          ? document.activeElement
          : null;
      if (!dialog.open) {
        if (typeof dialog.showModal === "function") {
          dialog.showModal();
        } else {
          dialog.setAttribute("open", "");
        }
      }
      requestAnimationFrame(() => {
        const target =
          tone === "danger" ? cancelBtnRef.current : confirmBtnRef.current;
        target?.focus();
      });
    } else if (dialog.open) {
      if (typeof dialog.close === "function") {
        dialog.close();
      } else {
        dialog.removeAttribute("open");
      }
      returnFocusRef.current?.focus();
      returnFocusRef.current = null;
    }
  }, [open, tone]);

  return (
    <dialog
      ref={ref}
      className="rt-confirm-dialog ag-viewfinder"
      role="alertdialog"
      aria-modal="true"
      aria-labelledby={titleId}
      aria-describedby={descId}
      onCancel={(e) => {
        e.preventDefault();
        onCancel();
      }}
      onClick={(e) => {
        if (e.target === ref.current) {
          onCancel();
        }
      }}
    >
      <div className="rt-confirm-body">
        <div
          className={`rt-confirm-icon ${
            tone === "danger" ? "is-danger" : "is-primary"
          }`}
          aria-hidden="true"
        >
          {tone === "danger" ? (
            <AlertTriangle size={18} />
          ) : (
            <HelpCircle size={18} />
          )}
        </div>
        <div className="rt-confirm-copy">
          <h2 id={titleId} className="rt-confirm-title">
            {title}
          </h2>
          <p id={descId} className="rt-confirm-desc">
            {message}
          </p>
        </div>
      </div>
      <div className="rt-confirm-actions">
        <button
          ref={cancelBtnRef}
          type="button"
          className="btn"
          onClick={onCancel}
        >
          {cancelLabel}
        </button>
        <button
          ref={confirmBtnRef}
          type="button"
          className={`btn ${tone === "danger" ? "btn-danger" : "btn-primary"}`}
          onClick={onConfirm}
        >
          {confirmLabel}
        </button>
      </div>
    </dialog>
  );
}
