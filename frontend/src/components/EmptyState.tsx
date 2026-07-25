import { useEffect, useRef, type ReactNode } from "react";
import { gsap, SplitText, prefersReducedMotion } from "../lib/gsap";

const CHIPS = [
  { text: "What happened with the share session errors?" },
  { text: "What is KAFKA-20720 about?" },
  { text: "How did the share session errors get resolved?" },
];

export function EmptyState({
  onPick,
  children,
}: {
  onPick: (q: string) => void;
  children?: ReactNode;
}) {
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const reduced = prefersReducedMotion();

    const wordmark = root.querySelector<HTMLElement>("[data-anim='wordmark']");
    const tagline = root.querySelector<HTMLElement>("[data-anim='tagline']");
    const input = root.querySelector<HTMLElement>("[data-anim='input']");
    const chips = root.querySelectorAll<HTMLElement>("[data-anim='chip']");

    const setFinal = () => {
      gsap.set([wordmark, tagline, input, ...chips], { opacity: 1, y: 0 });
    };

    if (reduced) {
      setFinal();
      return;
    }

    const ctx = gsap.context(() => {
      const tl = gsap.timeline();
      // Wordmark: SplitText char reveal — characters rise + sharpen into focus,
      // literally un-concealing themselves (the product's name made literal).
      // Absolute positions match the original CSS stagger (wordmark@300ms → 0).
      const split = SplitText.create(wordmark, { type: "chars" });
      tl.from(
        split.chars,
        { opacity: 0, y: 40, filter: "blur(8px)", stagger: 0.035, duration: 0.8, ease: "power3.out" },
        0,
      )
        .fromTo(tagline, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power2.out" }, 0.4)
        .fromTo(input, { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }, 0.6)
        .fromTo(
          chips,
          { opacity: 0, y: 6 },
          { opacity: 1, y: 0, duration: 0.3, ease: "power2.out", stagger: 0.1 },
          0.95,
        );
    }, root);

    return () => ctx.revert();
  }, []);

  return (
    <section
      ref={rootRef}
      className="mx-auto flex w-full max-w-[600px] flex-col items-center"
      style={{ paddingTop: "19vh", minHeight: "100dvh" }}
    >
      <span
        data-anim="wordmark"
        className="text-brand"
        style={{
          fontFamily: "var(--font-serif)",
          fontSize: "clamp(140px, 15vw, 200px)",
          letterSpacing: "0em",
          lineHeight: 0.9,
          display: "block",
          whiteSpace: "nowrap",
          fontWeight: 200,
        }}
      >
        Aletheia
      </span>

      <div data-anim="tagline" className="w-full" style={{ marginTop: 8 }}>
        <p
          className="mb-2 text-center italic whitespace-nowrap"
          style={{ fontFamily: "var(--font-serif)", fontSize: "22px", letterSpacing: "0.02em", lineHeight: 1.45 }}
        >
          <span style={{ color: "var(--text-secondary)" }}>Ask Aletheia.</span>{" "}
          <span style={{ color: "var(--accent-truth)" }}>She knows.</span>
        </p>
        <div data-anim="input" style={{ width: "100%" }}>
          {children}
        </div>
      </div>

      <div className="mt-8 flex flex-col items-center gap-1">
        {CHIPS.map((c) => (
          <button
            key={c.text}
            type="button"
            data-anim="chip"
            onClick={() => onPick(c.text)}
            className="text-center italic transition-colors duration-150 hoverFine:text-brand active:text-brand-hover"
            style={{
              fontFamily: "var(--font-serif)",
              fontSize: "15px",
              color: "var(--text-secondary)",
              background: "none",
              border: "none",
              borderRadius: 0,
              padding: "4px 0",
            }}
            data-cursor="hover"
          >
            {c.text}
          </button>
        ))}
      </div>
    </section>
  );
}
