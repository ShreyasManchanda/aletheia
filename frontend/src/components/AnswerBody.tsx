import { useEffect, useRef } from "react";
import { useReveal } from "../hooks/useReveal";
import { StreamingCursor } from "./ui/StreamingCursor";
import { emphasizeLine } from "../lib/emphasize";
import { gsap, prefersReducedMotion } from "../lib/gsap";

interface Props {
  answer: string;
  revealEnabled: boolean;
  forceReveal: boolean;
  onRevealComplete?: () => void;
}

export function AnswerBody({ answer, revealEnabled, forceReveal, onRevealComplete }: Props) {
  const { paragraphs, visible, complete, edgeKey } = useReveal(answer, {
    enabled: revealEnabled,
    forceReveal,
  });
  const calledRef = useRef(false);
  const chunkRefs = useRef<Map<string, HTMLSpanElement>>(new Map());
  const animatedRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (complete && onRevealComplete && !calledRef.current) {
      calledRef.current = true;
      onRevealComplete();
    }
  }, [complete, onRevealComplete]);

  // GSAP fade+blur-in layered on top of the existing reveal timing. Fires once
  // per chunk when its key enters the visible set. Reduced-motion → skip (the
  // opacity is already 1 via the inline style when visible).
  useEffect(() => {
    if (prefersReducedMotion()) return;
    visible.forEach((key) => {
      if (animatedRef.current.has(key)) return;
      animatedRef.current.add(key);
      const el = chunkRefs.current.get(key);
      if (!el) return;
      gsap.fromTo(
        el,
        { opacity: 0, filter: "blur(3px)" },
        { opacity: 1, filter: "blur(0px)", duration: 0.3, ease: "power2.out" },
      );
    });
  }, [visible]);

  return (
    <div
      aria-live="polite"
      className="prose-answer max-w-[720px] text-primary"
      style={{ fontFamily: "var(--font-serif)", fontSize: "18px", lineHeight: 1.65 }}
    >
      {paragraphs.map((p) => (
        <p key={p.key} className="mb-6 last:mb-0">
          {p.chunks.map((c) => {
            const isVisible = visible.has(c.key);
            const isEdge = revealEnabled && !forceReveal && !complete && c.key === edgeKey;
            const segments = isVisible ? emphasizeLine(c.text) : [];
            const setRef = (el: HTMLSpanElement | null) => {
              if (el) chunkRefs.current.set(c.key, el);
              else chunkRefs.current.delete(c.key);
            };
            return (
              <span key={c.key} aria-hidden={!isVisible}>
                <span
                  ref={setRef}
                  style={{
                    opacity: isVisible ? 1 : 0,
                    fontSize: c.lead ? "20px" : undefined,
                    display: "inline",
                  }}
                >
                  {segments.map((seg, i) =>
                    seg.emphasize ? (
                      <strong key={i} className="font-medium" style={{ color: "var(--brand)" }}>
                        {seg.text}
                      </strong>
                    ) : (
                      <span key={i}>{seg.text}</span>
                    ),
                  )}
                </span>
                {isEdge && <StreamingCursor />}
              </span>
            );
          })}
        </p>
      ))}
    </div>
  );
}
