import type { SourceCitation } from "../types/api";

export function parseTicketKey(text: string, sourceDocId: string): string | null {
  // [KAFKA-1234] inline or source_doc_id like apache_kafka_1234
  const inline = text.match(/\[([A-Z][A-Z0-9_]+-\d+)\]/);
  if (inline) return inline[1];
  const fromDoc = sourceDocId.match(/([A-Z][A-Z0-9_]+-\d+)/);
  if (fromDoc) return fromDoc[1];
  return null;
}

export function parseGithubPrNumber(sourceDocId: string): { kind: "pr" | "issue"; n: string } | null {
  // apache/kafka_pr_882 or apache_kafka_issue_42
  const m = sourceDocId.match(/_(pr|issue)_(\d+)$/i);
  if (!m) return null;
  const kind = m[1].toLowerCase() === "pr" ? "pr" : "issue";
  return { kind, n: m[2] };
}

export function buildExternalUrl(src: SourceCitation): { label: string; href: string } | null {
  if (src.source === "jira") {
    const key = parseTicketKey(src.text, src.source_doc_id);
    if (!key) return null;
    const base = import.meta.env.VITE_JIRA_BASE_URL?.replace(/\/$/, "") ?? "";
    return { label: "Open in Jira", href: `${base}/browse/${key}` };
  }
  if (src.source === "github") {
    const ref = parseGithubPrNumber(src.source_doc_id);
    const repo = import.meta.env.VITE_GITHUB_REPO;
    if (!ref || !repo) return null;
    const seg = ref.kind === "pr" ? "pull" : "issues";
    return { label: ref.kind === "pr" ? "Open PR" : "Open issue", href: `https://github.com/${repo}/${seg}/${ref.n}` };
  }
  return null; // slack omitted in v1
}