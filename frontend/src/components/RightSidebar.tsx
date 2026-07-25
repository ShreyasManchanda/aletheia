import { useEffect } from "react";
import { useStore } from "../store/useStore";
import { DataSourcesHealth } from "./DataSourcesHealth";
import { CitationDetail } from "./CitationDetail";
import { X } from "@phosphor-icons/react";
import type { HealthResponse } from "../types/api";

interface Props {
  health: HealthResponse | null;
  healthLoading: boolean;
  healthError: Error | null;
  onRetryHealth: () => void;
}

const CLOSED_WIDTH = 320;
const CITATION_WIDTH = 480;

export function RightSidebar({ health, healthLoading, healthError, onRetryHealth }: Props) {
  const open = useStore((s) => s.rightSidebarOpen);
  const setOpen = useStore((s) => s.setRightSidebar);
  const mode = useStore((s) => s.rightSidebarMode);
  const selectedChunkId = useStore((s) => s.selectedChunkId);
  const closeCitation = useStore((s) => s.closeCitation);
  const thread = useStore((s) => s.thread);

  const selectedSource =
    selectedChunkId != null
      ? thread.flatMap((t) => t.response.sources).find((s) => s.chunk_id === selectedChunkId) ?? null
      : null;

  const targetWidth = mode === "citation" ? CITATION_WIDTH : CLOSED_WIDTH;

  // Esc → close citation first, then close panel.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && open) {
        if (selectedChunkId != null) closeCitation();
        else setOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, selectedChunkId, closeCitation, setOpen]);

  if (!open) return null;

  return (
    <aside
      aria-label={mode === "citation" ? "Citation detail" : "Data sources"}
      className="scroll-area flex flex-col overflow-y-auto panel-glass"
      style={{
        position: "fixed",
        right: 0,
        top: 0,
        height: "100%",
        width: targetWidth,
        maxWidth: "100vw",
        pointerEvents: "auto",
        zIndex: 400,
      }}
    >
      <div className="flex items-center justify-between p-4 pb-2" style={{ flexShrink: 0 }}>
        <h2
          className="text-xs uppercase text-tertiary"
          style={{ fontFamily: "var(--font-sans)", letterSpacing: "0.15em", fontWeight: 500 }}
        >
          {mode === "citation" ? "Citation" : "Data sources"}
        </h2>
        <button
          onClick={() => setOpen(false)}
          aria-label="Close panel"
          className="rounded-card p-1.5 text-secondary hoverFine:bg-surface-2 transition-colors duration-150"
          data-cursor="hover"
        >
          <X size={16} aria-hidden="true" weight="bold" />
        </button>
      </div>
      <div className="scroll-area flex-1 overflow-y-auto">
        {mode === "citation" && selectedSource ? (
          <CitationDetail src={selectedSource} onClose={closeCitation} />
        ) : (
          <DataSourcesHealth
            health={health}
            loading={healthLoading}
            error={healthError}
            onRetry={onRetryHealth}
          />
        )}
      </div>
    </aside>
  );
}
