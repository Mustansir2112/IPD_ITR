import { create } from "zustand";

import type {
  InterruptData,
  ResultsResponse,
  SessionEvent,
  SessionStatus,
} from "../types";

interface ChatTurn {
  question: string;
  answer: string;
}

interface SessionState {
  sessionId: string | null;
  phase: string;
  percent: number;
  status: SessionStatus;
  auditTrail: string[];
  errors: string[];
  interruptData: InterruptData | null;
  interruptId: string | null;
  /** Ids already answered. The server also rejects duplicates, but tracking
   *  them here stops the UI re-rendering a question the user has answered. */
  answeredIds: string[];
  chatHistory: ChatTurn[];
  results: ResultsResponse | null;

  setSessionId: (id: string) => void;
  /** Adopts a session id that came from the URL rather than from an upload.
   *  Keeps existing state when the id matches, so a re-render does not wipe
   *  the chat history; resets when it is a different session. */
  adoptSessionId: (id: string) => void;
  updateFromSSE: (event: SessionEvent) => void;
  recordAnswer: (question: string, answer: string) => void;
  markAnswered: (interruptId: string | null) => void;
  updateFromResults: (results: ResultsResponse) => void;
  reset: () => void;
}

const initialState = {
  sessionId: null,
  phase: "initialized",
  percent: 0,
  status: "processing" as SessionStatus,
  auditTrail: [],
  errors: [],
  interruptData: null,
  interruptId: null,
  answeredIds: [],
  chatHistory: [],
  results: null,
};

export const useSessionStore = create<SessionState>((set) => ({
  ...initialState,

  setSessionId: (id) => set({ ...initialState, sessionId: id }),

  adoptSessionId: (id) =>
    set((state) => (state.sessionId === id ? {} : { ...initialState, sessionId: id })),

  updateFromSSE: (event) =>
    set((state) => {
      const alreadyAnswered =
        event.interrupt_id !== null && state.answeredIds.includes(event.interrupt_id);

      return {
        phase: event.phase,
        // The stream can briefly report an earlier phase while a node is
        // re-running after a resume; never let the bar travel backwards.
        percent: Math.max(state.percent, event.percent),
        status: event.status,
        auditTrail: mergeAudit(state.auditTrail, event.audit_trail),
        errors: event.errors,
        // Suppress an interrupt the user has already answered so the form does
        // not flash back up while the graph is resuming.
        interruptData: alreadyAnswered ? null : event.interrupt_data,
        interruptId: alreadyAnswered ? null : event.interrupt_id,
      };
    }),

  recordAnswer: (question, answer) =>
    set((state) => ({ chatHistory: [...state.chatHistory, { question, answer }] })),

  markAnswered: (interruptId) =>
    set((state) => ({
      answeredIds: interruptId
        ? [...state.answeredIds, interruptId]
        : state.answeredIds,
      interruptData: null,
      interruptId: null,
    })),

  updateFromResults: (results) =>
    set({
      results,
      auditTrail: results.audit_trail,
      errors: results.errors,
      status: results.final_outputs_ready ? "complete" : "processing",
    }),

  reset: () => set({ ...initialState }),
}));

/** The stream carries only the last few audit entries, so they are appended
 *  rather than replaced, and duplicates from overlapping windows dropped. */
function mergeAudit(existing: string[], incoming: string[]): string[] {
  if (incoming.length === 0) return existing;
  const seen = new Set(existing);
  const additions = incoming.filter((entry) => !seen.has(entry));
  return additions.length > 0 ? [...existing, ...additions] : existing;
}
