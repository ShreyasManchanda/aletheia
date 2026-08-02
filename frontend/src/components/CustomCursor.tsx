import { useEffect, useRef, useState } from "react";

/**
 * Custom ring cursor for fine-pointer devices.
 * Disabled (system cursor restored) on touch / coarse pointers only.
 */
export function CustomCursor() {
  const cursorRef = useRef<HTMLDivElement>(null);
  const target = useRef({ x: 0, y: 0 });
  const pos = useRef({ x: 0, y: 0 });
  const hoverRef = useRef(false);
  const [enabled, setEnabled] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;

    const fineMq = window.matchMedia("(hover: hover) and (pointer: fine)");
    const touchMq = window.matchMedia("(hover: none), (pointer: coarse)");

    const shouldEnable = () => fineMq.matches && !touchMq.matches;

    let raf = 0;
    let moveHandler: ((e: MouseEvent) => void) | null = null;

    const teardown = () => {
      if (moveHandler) {
        window.removeEventListener("mousemove", moveHandler);
        moveHandler = null;
      }
      if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
      document.documentElement.removeAttribute("data-custom-cursor");
      setEnabled(false);
    };

    const setup = () => {
      teardown();
      if (!shouldEnable()) return;

      document.documentElement.setAttribute("data-custom-cursor", "on");
      setEnabled(true);

      moveHandler = (e: MouseEvent) => {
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
      window.addEventListener("mousemove", moveHandler);

      const animate = () => {
        pos.current.x += (target.current.x - pos.current.x) * 0.25;
        pos.current.y += (target.current.y - pos.current.y) * 0.25;
        if (cursorRef.current) {
          cursorRef.current.style.transform = `translate3d(${pos.current.x}px, ${pos.current.y}px, 0) translate(-50%, -50%)`;
        }
        raf = requestAnimationFrame(animate);
      };
      raf = requestAnimationFrame(animate);
    };

    setup();

    const onChange = () => setup();
    fineMq.addEventListener("change", onChange);
    touchMq.addEventListener("change", onChange);

    return () => {
      teardown();
      fineMq.removeEventListener("change", onChange);
      touchMq.removeEventListener("change", onChange);
    };
  }, []);

  if (!enabled) return null;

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
