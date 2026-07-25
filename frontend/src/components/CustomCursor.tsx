import { useEffect, useRef } from "react";

export function CustomCursor() {
  const cursorRef = useRef<HTMLDivElement>(null);
  const target = useRef({ x: 0, y: 0 });
  const pos = useRef({ x: 0, y: 0 });
  const hoverRef = useRef(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const touch =
      window.matchMedia("(hover: none)").matches ||
      window.matchMedia("(pointer: coarse)").matches;
    if (reduced || touch || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
      return;
    }

    const handleMove = (e: MouseEvent) => {
      target.current = { x: e.clientX, y: e.clientY };
      const el = e.target as HTMLElement | null;
      const interactive =
        !!el?.closest(
          "[data-cursor='hover'], [data-cursor='typing'], a, button, [role='button'], input, textarea",
        );
      if (interactive !== hoverRef.current) {
        hoverRef.current = interactive;
        if (cursorRef.current) {
          cursorRef.current.dataset.hover = interactive ? "true" : "false";
        }
      }
    };
    window.addEventListener("mousemove", handleMove);

    let raf = 0;
    const animate = () => {
      pos.current.x += (target.current.x - pos.current.x) * 0.25;
      pos.current.y += (target.current.y - pos.current.y) * 0.25;
      if (cursorRef.current) {
        cursorRef.current.style.transform = `translate3d(${pos.current.x}px, ${pos.current.y}px, 0) translate(-50%, -50%)`;
      }
      raf = requestAnimationFrame(animate);
    };
    raf = requestAnimationFrame(animate);

    return () => {
      window.removeEventListener("mousemove", handleMove);
      cancelAnimationFrame(raf);
    };
  }, []);

  return (
    <div
      ref={cursorRef}
      className="custom-cursor"
      data-cursor-dot
      data-hover="false"
      aria-hidden="true"
    />
  );
}
