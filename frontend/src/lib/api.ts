import type { AskParams, AskResponse, EventGraphResponse, HealthResponse } from "../types/api";

const API_URL = import.meta.env.VITE_API_URL ?? "";
const ASK_TIMEOUT_MS = 60_000;

export class AskTimeoutError extends Error {
  constructor() {
    super("ask timeout");
    this.name = "AskTimeoutError";
  }
}

export class AskError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(`ask failed: ${status} ${detail}`);
    this.name = "AskError";
    this.status = status;
    this.detail = detail;
  }
}

export async function ask(
  params: AskParams,
  token: string,
  signal?: AbortSignal,
): Promise<AskResponse> {
  const search = new URLSearchParams({ query: params.query });
  if (params.conversation_id != null) search.set("conversation_id", String(params.conversation_id));
  if (params.top_k != null) search.set("top_k", String(params.top_k));

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), ASK_TIMEOUT_MS);
  const onAbort = () => controller.abort();
  signal?.addEventListener("abort", onAbort);

  try {
    const res = await fetch(`${API_URL}/ask?${search}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      signal: controller.signal,
    });
    if (!res.ok) {
      const detail = await res.text().catch(() => "");
      throw new AskError(res.status, detail);
    }
    return (await res.json()) as AskResponse;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new AskTimeoutError();
    }
    if (err instanceof AskError) throw err;
    if (signal?.aborted || controller.signal.aborted) throw new AskTimeoutError();
    throw err;
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener("abort", onAbort);
  }
}

export async function fetchHealth(token?: string): Promise<HealthResponse> {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;

  if (import.meta.env.DEV && !API_URL) {
    return {
      status: "healthy",
      checks: {
        qdrant: { status: "ok", message: "mocked (dev)" },
        redis: { status: "ok", message: "mocked (dev)" },
        postgres: { status: "ok", message: "mocked (dev)" },
        neo4j: { status: "ok", message: "mocked (dev)" },
        documents: { status: "ok", message: "mocked (dev)" },
      },
    };
  }

  const res = await fetch(`${API_URL}/health`, { headers });
  let body: HealthResponse | null = null;
  try {
    body = (await res.json()) as HealthResponse;
  } catch {
    body = null;
  }
  if (!res.ok) {
    if (body && typeof body.status === "string") {
      return { ...body, status: "unhealthy" };
    }
    throw new Error(`health http ${res.status}`);
  }
  if (!body) {
    throw new Error("health parse error");
  }
  return body;
}

export async function fetchEventGraph(
  eventId: string,
  token: string,
): Promise<EventGraphResponse> {
  const res = await fetch(`${API_URL}/events/${encodeURIComponent(eventId)}/graph`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new AskError(res.status, detail);
  }
  return (await res.json()) as EventGraphResponse;
}