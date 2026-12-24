import type { Work } from "../adapters/runtime";
export type Phase = "New" | "Running" | "Paused" | "InFlight" | "NeedsReview" | "Finished";
export interface Source {
  id: string; projectId?: string; title: string; edition: string; language: string;
  locator: string; text: string; revision: number;
  printedPage: string | null; filePage: number | null;
  pageCount?: number; hasPdfArtifact?: boolean;
  review: "pending" | "approved" | "rejected";
}
export interface Evidence {
  line?: number; page?:number|null; printedPage?:string|null;
  id: string; sourceId: string; sourceRevision: number;
  start: number; end: number; quote: string;
  status: "matched" | "stale" | "missing";
}
export interface Snapshot {
  work?:Work;
  schemaVersion: 1;
  mode: "fixture" | "runtime";
  project: {id: string; name: string; question: string};
  sources: Source[];
  evidence: Evidence[];
  claims: Array<{id:string; text:string; evidenceIds:string[];
    status:"pending"|"approved"|"stale"; objection:string|null;reply?:string;state?:string;author?:string}>;
  run: {id:string; phase:Phase; revision:number; spentMicros:number|null;
    budgetMicros:number|null; currency:string|null; pending:string|null};
  events: Array<{revision:number; kind:string; label:string;time?:number}>;
}
export interface Command {
  projectId:string; runId:string; expectedRevision:number; commandId:string;
  kind:"Pause"|"Resume";
}
export type Reply =
  | {ok:true; applied:boolean; snapshot:Snapshot}
  | {ok:false; code:"CONFLICT"|"DENIED"|"BUSY"|"OFFLINE"|"INVALID_STATE"};
export interface StudioPort {
  load(projectId:string, signal?:AbortSignal):Promise<Snapshot>;
  send(command:Command, signal?:AbortSignal):Promise<Reply>;
}
export function isExact(source:Source, span:Evidence):boolean {
  const chars = Array.from(source.text);
  return source.id === span.sourceId && source.revision === span.sourceRevision
    && span.status === "matched" && Number.isSafeInteger(span.start)
    && Number.isSafeInteger(span.end) && span.start >= 0
    && span.start < span.end && span.end <= chars.length
    && chars.slice(span.start, span.end).join("") === span.quote;
}
