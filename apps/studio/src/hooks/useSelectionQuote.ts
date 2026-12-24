import { useEffect, useState } from "react";

export interface SelectionQuote {
  source: string | undefined;
  start: number;
  end: number;
  quote: string;
}

function readSelectionQuote(): SelectionQuote | null {
  const sel = window.getSelection();
  if (!sel || !sel.rangeCount || sel.isCollapsed) return null;
  const range = sel.getRangeAt(0);
  const el =
    range.startContainer.parentElement?.closest<HTMLElement>("[data-source]");
  if (!el || !el.contains(range.endContainer)) return null;

  const plain = (r: Range) => {
    const f = r.cloneContents();
    f.querySelectorAll(".evidence-highlight-tag").forEach((n) => n.remove());
    return f.textContent ?? "";
  };

  const before = range.cloneRange();
  before.selectNodeContents(el);
  before.setEnd(range.startContainer, range.startOffset);
  const start = Array.from(plain(before)).length;
  const quote = plain(range);

  return quote.trim()
    ? {
        source: el.dataset.source,
        start,
        end: start + Array.from(quote).length,
        quote,
      }
    : null;
}

/** Tracks live Unicode code-point selections inside [data-source] elements. */
export function useSelectionQuote(): SelectionQuote | null {
  const [quote, setQuote] = useState<SelectionQuote | null>(null);

  useEffect(() => {
    function handleSelectionChange() {
      setQuote(readSelectionQuote());
    }
    document.addEventListener("selectionchange", handleSelectionChange);
    return () =>
      document.removeEventListener("selectionchange", handleSelectionChange);
  }, []);

  return quote;
}
