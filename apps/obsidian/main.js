const { Plugin, Notice, TFile } = require("obsidian");

module.exports = class ScriptoriumBridge extends Plugin {
  onload() {
    this.addCommand({
      id: "export-review",
      name: "Export current research note for review",
      callback: () => this.exportNotes([this.app.workspace.getActiveFile()]),
    });
    this.registerEvent(
      this.app.workspace.on("files-menu", (menu, files) => {
        if (
          !files.length ||
          !files.every(
            (file) => file instanceof TFile && file.extension === "md",
          )
        )
          return;
        menu.addItem((item) =>
          item
            .setTitle("Export for Scriptorium review")
            .onClick(() => this.exportNotes(files)),
        );
      }),
    );
  }

  async exportNotes(files) {
    if (
      !files.length ||
      files.length > 100 ||
      files.some((file) => !file || file.extension !== "md")
    ) {
      new Notice("Select 1–100 Scriptorium Markdown notes.");
      return;
    }
    try {
      const notes = await Promise.all(
        files.map((file) => this.app.vault.read(file)),
      );
      const projects = new Set(
        notes.map(
          (note) => note.match(/^scriptorium_project: "([a-f0-9]{16})"$/m)?.[1],
        ),
      );
      if (
        projects.size !== 1 ||
        projects.has(undefined) ||
        notes.some((note) => !note.includes("<!-- scriptorium:edit -->"))
      ) {
        new Notice("Select exported notes from the same Scriptorium project.");
        return;
      }
      const data = new Blob(
        [JSON.stringify({ schema: "ScriptoriumNotes/1", notes })],
        { type: "application/json" },
      );
      if (data.size > 4 * 1024 * 1024) {
        new Notice("Choose fewer notes. The export limit is 4 MB.");
        return;
      }
      const link = document.createElement("a");
      link.href = URL.createObjectURL(data);
      link.download = "scriptorium-review.json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } catch {
      new Notice("Could not read the selected notes.");
    }
  }
};
