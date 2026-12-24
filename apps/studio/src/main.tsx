import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles/tokens.css";
import "./styles/studio.css";
import { createFixtureAdapter } from "./adapters/fixturePort";
import { StudioPortProvider } from "./adapters/studioPortContext";
import { App } from "./App";

const { port, controller } = createFixtureAdapter({ latencyMs: 0 });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <StudioPortProvider port={port} fixtureController={controller}>
      <App />
    </StudioPortProvider>
  </StrictMode>
);
