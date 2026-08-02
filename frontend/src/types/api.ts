export type QueryRoute = "event" | "factual" | "general";

export interface SourceCitation {
  chunk_id: string;
  source: "slack" | "jira" | "github" | "unknown";
  source_doc_id: string;
  source_scope: string | null;
  source_scope_name: string;
  score: number;
  text: string;
  chunk_index: number;
  author_email: string | null;
  graph_expanded: boolean;
  created_at: string | null;
}

export interface TimelineEntry {
  chunk_id: string;
  source: string;
  source_scope: string | null;
  source_scope_name?: string | null;
  created_at: string | null;
  event_id?: string;
  event_title?: string;
  from_timeline?: boolean;
  text?: string;
  source_doc_id?: string;
}

export interface AskResponse {
  query: string;
  answer: string;
  sources: SourceCitation[];
  total: number;
  user_id: string;
  conversation_id: number;
  route: QueryRoute;
  entities: string[];
  timeline: TimelineEntry[];
}

export interface AskParams {
  query: string;
  conversation_id?: number;
  top_k?: number;
}

export interface HealthChecks {
  qdrant: { status: "ok" | "error"; message: string };
  redis: { status: "ok" | "error"; message: string };
  postgres: { status: "ok" | "error"; message: string };
  neo4j: { status: "ok" | "error"; message: string };
  documents: { status: "ok" | "empty"; message: string };
}

export interface HealthResponse {
  status: "healthy" | "unhealthy";
  checks: HealthChecks;
}

export interface GraphNode {
  id: string;
  type: "event" | "slack" | "jira" | "github";
  label: string;
  source_doc_id: string | null;
}

export interface GraphEdge {
  source: string;
  target: string;
  relationship: string;
}

export interface EventGraphResponse {
  event_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export const hasSources = (r: AskResponse): boolean => r.total > 0;

export const hasReconstructedTimeline = (r: AskResponse): boolean =>
  r.timeline.some((e) => e.from_timeline === true);

const UNCERTAINTY_ANCHORS = [
  "nothing in what i can see",
  "couldn't find a clear record",
  "could not find a clear record",
  "outside what i have access to",
];

export const matchesUncertaintyAnchors = (r: AskResponse): boolean => {
  const a = r.answer.toLowerCase();
  return UNCERTAINTY_ANCHORS.some((anchor) => a.includes(anchor));
};

export type AnswerCase = "A" | "B" | "C";

export const classifyAnswer = (r: AskResponse): AnswerCase => {
  if (r.total > 0) return "C";
  return matchesUncertaintyAnchors(r) ? "A" : "B";
};