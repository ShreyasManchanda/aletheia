import { useMemo } from "react";
import type { AskResponse, TimelineEntry, SourceCitation } from "../types/api";
import { sourceIcon } from "./icons";
import { formatDayLabel, formatTimeOnly, utcDayKey } from "../lib/datetime";
import { Eyebrow } from "./Eyebrow";

interface Props {
  response: AskResponse;
  onSelect: (chunkId: string) => void;
}

function sourceLabel(source: string): string {
  switch (source.toLowerCase()) {
    case "jira":
      return "Jira";
    case "slack":
      return "Slack";
    case "github":
      return "GitHub";
    default:
      return source.charAt(0).toUpperCase() + source.slice(1);
  }
}

/** Prefer citation display name; fall back to timeline field / humanized scope id. */
function scopeLabel(entry: TimelineEntry, citation: SourceCitation | undefined): string | null {
  const named = (citation?.source_scope_name || entry.source_scope_name || "").trim();
  if (named) {
    return named.startsWith("#") ? named.slice(1) : named;
  }
  const raw = entry.source_scope?.trim();
  if (!raw) return null;
  if (/^[A-Z]+$/.test(raw)) return raw; // Jira project keys
  if (raw.startsWith("C") && raw.length > 1 && raw[1] === raw[1].toLowerCase()) {
    return raw.slice(1); // Cincidents → incidents
  }
  if (raw.includes("/")) return raw; // github repos
  return raw;
}

function excerptFor(
  entry: TimelineEntry,
  citation: SourceCitation | undefined,
): string {
  if (entry.text?.trim()) return entry.text.trim();
  return citation?.text?.trim() ?? "";
}

export function Timeline({ response, onSelect }: Props) {
  const rows = useMemo(
    () => response.timeline.filter((e) => e.from_timeline === true),
    [response.timeline],
  );

  const byChunk = useMemo(() => {
    const map = new Map<string, SourceCitation>();
    for (const s of response.sources) map.set(s.chunk_id, s);
    return map;
  }, [response.sources]);

  const eventTitle = useMemo(() => {
    for (const e of rows) if (e.event_title) return e.event_title as string;
    return null;
  }, [rows]);

  if (rows.length === 0) return null;

  let lastDay: string | null = null;

  return (
    <section aria-label="Event reconstruction" className="mt-2">
      <Eyebrow as="h3" animate={false}>
        Event reconstruction
      </Eyebrow>
      {eventTitle && (
        <h3
          className="mb-5 max-w-[680px] text-primary"
          style={{
            fontFamily: "var(--font-serif)",
            fontSize: "20px",
            fontWeight: 500,
            lineHeight: 1.35,
          }}
        >
          {eventTitle}
        </h3>
      )}

      <ol
        className="relative ml-1 pl-6"
        style={{ borderLeft: "1px solid color-mix(in srgb, var(--accent-terra) 55%, transparent)" }}
      >
        {rows.map((entry, i) => {
          const citation = byChunk.get(entry.chunk_id);
          const Icon = sourceIcon(entry.source);
          const body = excerptFor(entry, citation);
          const scope = scopeLabel(entry, citation);
          const day = utcDayKey(entry.created_at);
          const showDay = day != null && day !== lastDay;
          if (day) lastDay = day;
          const time = entry.created_at ? formatTimeOnly(entry.created_at) : "";
          const label = sourceLabel(entry.source);

          return (
            <li key={`${entry.chunk_id}-${i}`} className="list-none">
              {showDay && entry.created_at && (
                <div
                  className="mb-2 mt-1 text-xs uppercase text-tertiary tabular"
                  style={{
                    fontFamily: "var(--font-sans)",
                    letterSpacing: "0.08em",
                    fontWeight: 500,
                  }}
                >
                  {formatDayLabel(entry.created_at)}
                </div>
              )}
              <div
                className="hoverFine-timeline-row group relative -ml-6 mb-4 cursor-pointer rounded-card px-3 py-2.5 transition-colors duration-200"
                onClick={() => onSelect(entry.chunk_id)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelect(entry.chunk_id);
                  }
                }}
                aria-label={`${label}${scope ? ` in ${scope}` : ""}: ${body.slice(0, 80) || "Open citation"}`}
              >
                <span
                  aria-hidden="true"
                  className="absolute -left-[7px] top-3.5 h-2.5 w-2.5 rounded-full transition-transform duration-200 group-hover:scale-[1.25]"
                  style={{
                    background: "var(--accent-terra)",
                    transformOrigin: "center",
                    boxShadow: "0 0 0 2px var(--bg-page)",
                  }}
                />

                <div
                  className="mb-1.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-secondary tabular"
                  style={{ fontFamily: "var(--font-mono)" }}
                >
                  {time && (
                    <time dateTime={entry.created_at ?? undefined}>{time}</time>
                  )}
                  <span className="text-tertiary" aria-hidden="true">
                    ·
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-secondary">
                    <Icon size={13} aria-hidden="true" weight="bold" />
                    {label}
                  </span>
                  {scope && (
                    <span className="text-tertiary">#{scope}</span>
                  )}
                </div>

                {body && (
                  <p
                    className="line-clamp-3 max-w-[680px] text-primary"
                    style={{
                      fontFamily: "var(--font-serif)",
                      fontSize: "16px",
                      lineHeight: 1.55,
                    }}
                  >
                    {body}
                  </p>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
