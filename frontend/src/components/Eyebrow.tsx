import { useEffect, useRef, type ReactNode } from "react";
import { gsap, SplitText, prefersReducedMotion } from "../lib/gsap";

interface Props {
  children: ReactNode;
  className?: string;
  as?: "h2" | "h3" | "p" | "span";
  /** When false, skip the SplitText entrance animation (e.g. inside a
   *  dialog that mounts/unmounts on every open — animating every time
   *  looks like a loading skeleton, not a reveal). Default: true. */
  animate?: boolean;
}

export function Eyebrow({ children, className = "", as = "h2", animate = true }: Props) {
  const textRef = useRef<HTMLSpanElement>(null);
  const Tag = as as "h2";

  useEffect(() => {
    if (!animate) return;
    const el = textRef.current;
    if (!el) return;
    if (prefersReducedMotion()) {
      gsap.set(el, { opacity: 1 });
      return;
    }
    const split = SplitText.create(el, { type: "words", mask: "words" });
    const ctx = gsap.context(() => {
      gsap.from(split.words, {
        yPercent: 100,
        opacity: 0,
        stagger: 0.02,
        duration: 0.4,
        ease: "power2.out",
      });
    });
    return () => {
      ctx.revert();
      split.revert();
    };
  }, [animate]);

  return (
    <Tag
      className={`mb-2 flex items-center gap-2 text-xs uppercase text-tertiary ${className}`}
      style={{ fontFamily: "var(--font-sans)", letterSpacing: "0.15em", fontWeight: 500 }}
    >
      <span ref={textRef} style={{ display: "inline-block", overflow: "hidden" }}>
        {children}
      </span>
    </Tag>
  );
}
