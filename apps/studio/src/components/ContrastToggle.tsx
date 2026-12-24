import { useContrastTheme } from "../hooks/useContrastTheme";

/** Iconic half-moon contrast switch (Gallery Light ⇄ Obsidian Ink). */
export function ContrastToggle() {
  const { theme, toggle } = useContrastTheme();
  const isObsidian = theme === "obsidian";

  return (
    <button
      type="button"
      className="ag-contrast-toggle"
      aria-pressed={isObsidian}
      aria-label="切换画廊白与深墨高对比模式"
      title={isObsidian ? "切换回光学画廊浅色模式" : "切换至深墨高对比模式"}
      data-testid="contrast-toggle-btn"
      onClick={toggle}
    >
      <span className="ag-contrast-orb" aria-hidden="true" />
      <span className="ag-contrast-label">{isObsidian ? "INK" : "LAB"}</span>
    </button>
  );
}
