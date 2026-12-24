import { useEffect } from "react";

interface StudioShortcutHandlers {
  onToggleLibrary: () => void;
  onToggleClaims: () => void;
  onToggleEvents: () => void;
  onToggleCompare: () => void;
}

/** Global Alt+1 / Alt+2 / Alt+3 / Alt+C keyboard navigation for Studio. */
export function useStudioShortcuts({
  onToggleLibrary,
  onToggleClaims,
  onToggleEvents,
  onToggleCompare,
}: StudioShortcutHandlers): void {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (!event.altKey) return;
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.isContentEditable)
      ) {
        return;
      }

      if (event.key === "1") {
        event.preventDefault();
        onToggleLibrary();
      } else if (event.key === "2") {
        event.preventDefault();
        onToggleClaims();
      } else if (event.key === "3") {
        event.preventDefault();
        onToggleEvents();
      } else if (event.key.toLowerCase() === "c") {
        event.preventDefault();
        onToggleCompare();
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onToggleLibrary, onToggleClaims, onToggleEvents, onToggleCompare]);
}
