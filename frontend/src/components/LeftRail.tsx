import { createPortal } from "react-dom";
import { useStore } from "../store/useStore";
import { Plus, X } from "@phosphor-icons/react";
import { Eyebrow } from "./Eyebrow";

interface Props {
  onJumpToTurn: (index: number) => void;
  activeTurnIndex: number | null;
}

export function LeftRail({ onJumpToTurn, activeTurnIndex }: Props) {
  const open = useStore((s) => s.leftRailOpen);
  const setOpen = useStore((s) => s.setLeftRail);
  const newConversation = useStore((s) => s.newConversation);
  const thread = useStore((s) => s.thread);

  if (!open) return null;

  return createPortal(
    <div
      className="fixed left-0 top-0 z-drawer flex h-full w-72 flex-col panel-glass"
      style={{
        zIndex: "var(--z-drawer)",
        maxWidth: "85vw",
        borderRadius: "0 var(--radius-panel) var(--radius-panel) 0",
        overscrollBehavior: "contain",
      }}
      role="dialog"
      aria-modal="true"
      aria-label="Thread navigation"
    >
      <div className="flex items-center justify-between border-b border-border p-4">
        <Eyebrow className="mb-0 flex-1" animate={false}>Thread</Eyebrow>
        <div className="flex items-center gap-1">
          <button
            onClick={() => {
              newConversation();
              setOpen(false);
            }}
            aria-label="New conversation"
            className="flex items-center gap-1.5 rounded-card px-2 py-1.5 text-sm text-primary hoverFine:bg-surface-2"
            data-cursor="hover"
          >
            <Plus size={14} aria-hidden="true" weight="bold" />
            New
          </button>
          <button
            onClick={() => setOpen(false)}
            aria-label="Close thread navigation"
            className="rounded-card p-1.5 text-secondary hoverFine:bg-surface-2"
            data-cursor="hover"
          >
            <X size={16} aria-hidden="true" weight="bold" />
          </button>
        </div>
      </div>

      <nav aria-label="Current thread turns" className="scroll-area flex-1 overflow-y-auto px-2 pb-3">
        {thread.length === 0 && (
          <div
            className="px-2 py-4 text-xs text-tertiary"
            style={{ fontFamily: "var(--font-sans)" }}
          >
            No conversation yet.
          </div>
        )}
        {thread.map((t, i) => {
          const ts = new Date(t.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
          return (
            <button
              key={t.id}
              onClick={() => {
                onJumpToTurn(i);
                setOpen(false);
              }}
              aria-current={activeTurnIndex === i ? "true" : undefined}
              className="hoverFine-hover_rail-link block w-full rounded-card border-l-2 px-2 py-1.5 text-left text-sm"
              style={{
                fontFamily: "var(--font-sans)",
                borderLeftColor:
                  activeTurnIndex === i ? "var(--brand)" : "transparent",
                background:
                  activeTurnIndex === i ? "var(--bg-surface-2)" : "transparent",
                color: "var(--text-primary)",
              }}
              title={t.response.query}
            >
              <span className="truncate block">{t.response.query}</span>
              <span
                className="mt-0.5 block text-xs"
                style={{ fontFamily: "var(--font-mono)", color: "var(--text-tertiary)" }}
              >
                {ts}
              </span>
            </button>
          );
        })}
      </nav>
    </div>,
    document.body,
  );
}
