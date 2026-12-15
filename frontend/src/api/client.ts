import axios from "axios";

import type {
  HealthResponse,
  TaxPolicy,
  ResultsResponse,
  StartSessionResponse,
} from "../types";

/** Vite proxies /api to the FastAPI server on port 8000. EventSource is
 *  deliberately not wrapped here -- it is a native browser API used directly
 *  in ProcessingPage, where its lifecycle is tied to the component. */
export const teamMode = document.querySelector('meta[name="itr-team"]') !== null;

const api = axios.create({ baseURL: "/api" });

export async function getPolicies() {
  return (await api.get<{ default: string; policies: TaxPolicy[] }>("/policies")).data;
}

export async function startSession(files: File[], options: Record<string, string>): Promise<StartSessionResponse> {
  const form = new FormData();
  for (const [key, value] of Object.entries(options)) form.append(key, value);
  files.forEach((file) => form.append("files", file));
  const { data } = await api.post<StartSessionResponse>("/sessions/start", form);
  return data;
}

export async function resumeSession(
  sessionId: string,
  userInput: unknown,
  interruptId: string | null,
): Promise<void> {
  // interrupt_id is echoed back so the server can reject an answer aimed at a
  // question that has already been answered.
  await api.post(`/sessions/${sessionId}/resume`, {
    user_input: userInput,
    interrupt_id: interruptId,
  });
}

export async function reopenDonationReview(sessionId: string): Promise<void> {
  await api.post(`/sessions/${sessionId}/review-donation`);
}

export async function getResults(sessionId: string): Promise<ResultsResponse> {
  const { data } = await api.get<ResultsResponse>(`/sessions/${sessionId}/results`);
  return data;
}

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>("/health");
  return data;
}

export async function downloadArtifact(
  sessionId: string,
  artifact: "json" | "pdf",
): Promise<void> {
  const response = await api.get(`/sessions/${sessionId}/download/${artifact}`, {
    responseType: "blob",
  });

  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement("a");
  link.href = url;
  link.download =
    artifact === "json" ? `${sessionId}_ITR.json` : `${sessionId}_Summary.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export function eventsUrl(sessionId: string): string {
  return `/api/sessions/${sessionId}/events`;
}
