import type { SourceCitation } from "../types/api";
import { sourceIcon } from "./icons";
import { parseTicketKey } from "../lib/links";
import { formatShortDate } from "../lib/datetime";

interface Props {
  src: SourceCitation;
  onSelect: (chunkId: string) => void;
  selected?: boolean;
  hovered?: boolean;
}

export function CitationCard({ src, onSelect, selected, hovered }: Props) {
  const Icon = sourceIcon(src.source);
  const scopeName = (src.source_scope_name || "").replace(/^#/, "").trim();
  const idLine =
    src.source === "jira"
      ? parseTicketKey(src.text, src.source_doc_id) ?? src.source_doc_id
      : src.source === "slack"
        ? scopeName
          ? `#${scopeName}`
          : "Slack"
        : src.source === "github"
          ? src.source_doc_id?.replace(/^https?:\/\/github\.com\//, "") || src.source_doc_id
          : src.source_doc_id;
  const titleLine =
    src.text
      .split(/\n+/)[0]
      ?.replace(/^\[[A-Z][A-Z0-9_]+-\d+\]\s*/, "")
      .replace(/^\[[^\]]+\]\s*/, "") // [09:00 alice]
      .trim() || src.source_doc_id;
  const meta = [
    src.source === "slack" ? null : scopeName ? `#${scopeName}` : src.source_scope_name,
    src.created_at ? formatShortDate(src.created_at) : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <button
      type="button"
      onClick={() => onSelect(src.chunk_id)}
      aria-label={`Source: ${idLine}, ${titleLine}`}
      data-cursor="hover"
      className={`group block w-[280px] flex-shrink-0 rounded-card border border-border bg-surface p-3 text-left transition-[border-color,box-shadow,transform] duration-200 hoverFine-hover_card ${
        selected
          ? "border-brand border-2 bg-[color-mix(in_srgb,var(--accent-truth-bg)_12%,transparent)]"
          : ""
      } ${hovered ? "border-brand shadow-md scale-[1.02]" : ""}`}
    >
      <div className="mb-1 flex items-center gap-2 text-brand">
        <Icon size={16} aria-hidden="true" weight="bold" />
        <span
          className="truncate-1 font-mono text-sm font-semibold"
          style={{ fontFamily: "var(--font-mono)", letterSpacing: "0.1em" }}
        >
          {idLine}
        </span>
      </div>
      <div
        className="line-clamp-2 text-sm text-primary"
        style={{ fontFamily: "var(--font-sans)" }}
      >
        {titleLine}
      </div>
      {meta && (
        <div className="mt-1 text-xs text-secondary truncate-1" style={{ fontFamily: "var(--font-sans)" }}>
          {meta}
        </div>
      )}
    </button>
  );
}
