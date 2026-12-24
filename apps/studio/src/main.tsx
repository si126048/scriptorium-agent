import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles/tokens.css";
import "./styles/studio.css";
import { createFixtureAdapter } from "./adapters/fixturePort";
import { StudioPortProvider } from "./adapters/studioPortContext";
import { App } from "./App";
import { session, runtime } from "./adapters/runtime";
import { Workspace } from "./Workspace";
import "./styles/runtime.css";

const { port, controller } = createFixtureAdapter({ latencyMs: 0 });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {session ? (
      <StudioPortProvider port={runtime}>
        <Workspace />
      </StudioPortProvider>
    ) : (
      <StudioPortProvider port={port} fixtureController={controller}>
        <App />
      </StudioPortProvider>
    )}
  </StrictMode>,
);
