import { useEffect, useRef, useState } from "react";
import type { AskResponse } from "../types/api";
import { classifyAnswer, hasReconstructedTimeline } from "../types/api";
import { AnswerBody } from "./AnswerBody";
import { CitationStrip } from "./CitationStrip";
import { Timeline } from "./Timeline";
import { ConnectionGraph } from "./ConnectionGraph";
import { AnswerSkeleton } from "./AnswerSkeleton";
import type { UIState } from "../store/useStore";

interface Props {
  turn: { id: string; response: AskResponse; revealComplete: boolean; ts: number };
  revealCapAvailable: boolean;
  store: UIState;
}

function getTimelineEventIds(response: AskResponse): string[] {
  const ids = new Set<string>();
  for (const entry of response.timeline) {
    if (entry.from_timeline === true && entry.event_id) {
      ids.add(entry.event_id);
    }
  }
  return Array.from(ids);
}

export function TurnItem({
  turn,
  revealCapAvailable,
  store,
}: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const caseLabel = classifyAnswer(turn.response);
  const showTimeline = hasReconstructedTimeline(turn.response);
  const eventIds = getTimelineEventIds(turn.response);
  const [revealEnabledFrozen] = useState(
    () => revealCapAvailable && !turn.revealComplete,
  );
  const revealEnabled = revealEnabledFrozen;
  const forceReveal = turn.revealComplete;
  const [citationsVisible, setCitationsVisible] = useState(
    forceReveal || !revealEnabled || turn.revealComplete,
  );
  const [hoveredChunkId, setHoveredChunkId] = useState<string | null>(null);

  useEffect(() => {
    if (ref.current) ref.current.scrollIntoView({ behavior: "smooth", block: "start" });
  }, []);

  return (
    <article
      ref={ref}
      className="turn-in scroll-mt-16"
      aria-labelledby={`q-${turn.id}`}
      tabIndex={-1}
    >
      <h2
        id={`q-${turn.id}`}
        className="mb-6 max-w-[720px] italic text-secondary"
        style={{ fontFamily: "var(--font-serif)", fontSize: "20px", lineHeight: 1.45 }}
      >
        {turn.response.query}
      </h2>

      <div className="chat-bubble p-6">
        <AnswerBody
          answer={turn.response.answer}
          revealEnabled={revealEnabled}
          forceReveal={forceReveal}
          onRevealComplete={() => {
            store.setTurnRevealComplete(turn.id);
            setCitationsVisible(true);
          }}
        />

        {caseLabel === "B" && (
          <p className="mt-3 text-sm text-secondary">
            No sources came back for this.
          </p>
        )}

        {caseLabel === "C" && (
          <div className={`mt-4 transition-opacity duration-quick ${citationsVisible ? "opacity-100" : "opacity-0 pointer-events-none"}`}>
            <CitationStrip
              sources={turn.response.sources}
              onSelect={store.openCitation}
              selectedChunkId={store.selectedChunkId}
              hoveredChunkId={hoveredChunkId}
            />
          </div>
        )}
        {showTimeline && eventIds.length > 0 && (
          <div className={`mt-8 transition-opacity duration-quick ${citationsVisible ? "opacity-100" : "opacity-0 pointer-events-none"}`}>
            <Timeline response={turn.response} onSelect={store.openCitation} />
            <ConnectionGraph
              response={turn.response}
              eventIds={eventIds}
              onSelectChunk={store.openCitation}
              onHoverChunk={setHoveredChunkId}
            />
          </div>
        )}
      </div>
    </article>
  );
}

function AskStatusCard({
  title,
  detail,
  onRetry,
  onDismiss,
}: {
  title: string;
  detail?: string | null;
  onRetry: () => void;
  onDismiss: () => void;
}) {
  return (
    <div
      className="max-w-[720px] rounded-card bg-surface"
      style={{ borderLeft: "3px solid var(--warn-rose)", padding: "20px 24px" }}
      role="alert"
    >
      <p
        className="font-semibold text-primary"
        style={{ fontFamily: "var(--font-sans)", fontSize: "14px" }}
      >
        {title}
      </p>
      {detail && (
        <p
          className="mt-1 text-tertiary"
          style={{ fontFamily: "var(--font-mono)", fontSize: "13px" }}
        >
          {detail}
        </p>
      )}
      <div className="mt-4 flex items-center gap-4">
        <button
          type="button"
          onClick={onRetry}
          className="font-medium text-brand transition-colors duration-200 hoverFine:text-brand-hover"
          style={{ fontFamily: "var(--font-sans)", fontSize: "14px" }}
        >
          Retry
        </button>
        <button
          type="button"
          onClick={onDismiss}
          className="font-medium text-tertiary transition-colors duration-200 hoverFine:text-secondary"
          style={{ fontFamily: "var(--font-sans)", fontSize: "14px" }}
        >
          Dismiss
        </button>
      </div>
    </div>
  );
}

export function PendingTurn({
  query,
  status,
  errorMessage,
  onRetry,
  onDismiss,
}: {
  query: string;
  status: "loading" | "error" | "timeout";
  errorMessage?: string | null;
  onRetry: () => void;
  onDismiss: () => void;
}) {
  return (
    <article className="turn-in scroll-mt-16">
      <h2
        className="mb-6 max-w-[720px] italic text-secondary"
        style={{ fontFamily: "var(--font-serif)", fontSize: "20px", lineHeight: 1.45 }}
      >
        {query || "…"}
      </h2>
      <div className="max-w-[720px]">
        {status === "loading" && (
          <div className="chat-bubble p-6">
            <AnswerSkeleton />
            <button
              type="button"
              onClick={onDismiss}
              className="mt-4 font-medium text-tertiary transition-colors duration-200 hoverFine:text-secondary"
              style={{ fontFamily: "var(--font-sans)", fontSize: "13px" }}
            >
              Cancel
            </button>
          </div>
        )}
        {status === "timeout" && (
          <AskStatusCard
            title="This is taking longer than usual."
            onRetry={onRetry}
            onDismiss={onDismiss}
          />
        )}
        {status === "error" && (
          <AskStatusCard
            title="Something broke retrieving this."
            detail={errorMessage}
            onRetry={onRetry}
            onDismiss={onDismiss}
          />
        )}
      </div>
    </article>
  );
}
