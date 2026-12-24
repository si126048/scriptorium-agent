import { createContext, useContext, type ReactNode } from "react";
import type { StudioPort } from "../contracts/studio-contract";
import type { FixtureController } from "./fixturePort";

export interface StudioPortContextValue {
  port: StudioPort;
  fixtureController?: FixtureController;
}

const StudioPortContext = createContext<StudioPortContextValue | null>(null);

export interface StudioPortProviderProps {
  port: StudioPort;
  fixtureController?: FixtureController;
  children: ReactNode;
}

export function StudioPortProvider({
  port,
  fixtureController,
  children,
}: StudioPortProviderProps) {
  return (
    <StudioPortContext.Provider value={{ port, fixtureController }}>
      {children}
    </StudioPortContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useStudioPort(): StudioPortContextValue {
  const value = useContext(StudioPortContext);
  if (!value) {
    throw new Error("useStudioPort 必须在 StudioPortProvider 内部使用");
  }
  return value;
}
