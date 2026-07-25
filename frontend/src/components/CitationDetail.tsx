import type { SourceCitation } from "../types/api";
import { sourceIcon } from "./icons";
import { buildExternalUrl } from "../lib/links";
import { formatTimestamp } from "../lib/datetime";
import { X, ArrowSquareOut } from "@phosphor-icons/react";

interface Props {
  src: SourceCitation;
  onClose: () => void;
}

export function CitationDetail({ src, onClose }: Props) {
  const Icon = sourceIcon(src.source);
  const title = src.text.split(/\n+/)[0]?.replace(/^\[[A-Z][A-Z0-9_]+-\d+\]\s*/, "").trim() || src.source_doc_id;
  const external = buildExternalUrl(src);

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b border-border px-4 py-3">
        <div className="flex items-center gap-2 min-w-0">
          <Icon size={16} aria-hidden="true" weight="bold" className="text-brand flex-shrink-0" />
          <h2
            className="truncate-1 font-mono text-sm font-semibold text-brand"
            style={{ fontFamily: "var(--font-mono)", letterSpacing: "0.1em" }}
          >
            {src.source_doc_id}
          </h2>
        </div>
        <button
          onClick={onClose}
          aria-label="Close citation detail"
          className="rounded-card p-1.5 text-secondary hoverFine:bg-surface-2"
          data-cursor="hover"
        >
          <X size={16} aria-hidden="true" weight="bold" />
        </button>
      </header>

      <div className="scroll-area h-full overflow-y-auto px-4 py-3">
        <h3 className="mb-4 text-base text-primary" style={{ fontFamily: "var(--font-serif)", lineHeight: 1.5 }}>
          {title}
        </h3>

        {/* Vertical metadata list */}
        <div className="mb-4 space-y-1 text-xs text-secondary" style={{ fontFamily: "var(--font-sans)" }}>
          <div>
            <span className="font-medium text-tertiary">Where</span>
            {" · "}
            <span className="text-primary">{src.source_scope_name}</span>
          </div>
          <div>
            <span className="font-medium text-tertiary">Author</span>
            {" · "}
            <span className="text-primary">{src.author_email ?? "—"}</span>
          </div>
          <div>
            <span className="font-medium text-tertiary">Created</span>
            {" · "}
            <span className="text-primary">{src.created_at ? formatTimestamp(src.created_at) : "—"}</span>
          </div>
          <div>
            <span className="font-medium text-tertiary">Chunk</span>
            {" · "}
            <span className="text-primary">{src.chunk_index}</span>
          </div>
          <div>
            <span className="font-medium text-tertiary">Score</span>
            {" · "}
            <span className="font-mono text-primary" style={{ fontFamily: "var(--font-mono)" }}>
              {src.score.toFixed(3)}
            </span>
          </div>
        </div>

        {/* Chunk body */}
        <div
          className="rounded-card border border-border p-3 text-sm leading-relaxed text-primary"
          style={{
            fontFamily: "var(--font-serif)",
            background: "var(--accent-truth-bg)",
            lineHeight: 1.65,
          }}
        >
          {src.text}
        </div>

        {external && (
          <a
            href={external.href}
            target="_blank"
            rel="noreferrer noopener"
            className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-brand hoverFine:underline"
            style={{ fontFamily: "var(--font-sans)" }}
            data-cursor="hover"
          >
            <ArrowSquareOut size={12} aria-hidden="true" weight="bold" />
            {external.label}
          </a>
        )}
      </div>
    </div>
  );
}
