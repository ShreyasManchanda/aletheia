/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        page: "var(--bg-page)",
        surface: "var(--bg-surface)",
        "surface-2": "var(--bg-surface-2)",
        primary: "var(--text-primary)",
        secondary: "var(--text-secondary)",
        tertiary: "var(--text-tertiary)",
        border: "var(--border)",
        "border-strong": "var(--border-strong)",
        brand: "var(--brand)",
        "brand-hover": "var(--brand-hover)",
        "brand-soft": "var(--brand-soft)",
        "accent-truth": "var(--accent-truth)",
        "accent-truth-bg": "var(--accent-truth-bg)",
        terra: "var(--accent-terra)",
        rose: "var(--warn-rose)",
      },
      fontFamily: {
        serif: ["var(--font-serif)"],
        sans: ["var(--font-sans)"],
        mono: ["var(--font-mono)"],
      },
      fontSize: {
        "doc-xs": ["12px", { lineHeight: "1.5" }],
        "doc-sm": ["14px", { lineHeight: "1.5" }],
        "doc-base": ["17px", { lineHeight: "1.65" }],
        "doc-lg": ["20px", { lineHeight: "1.45" }],
        "doc-xl": ["28px", { lineHeight: "1.3" }],
        "doc-2xl": ["40px", { lineHeight: "1.2" }],
        hero: ["clamp(96px, 12vw, 144px)", { lineHeight: "1.0" }],
      },
      spacing: {
        1: "4px",
        2: "8px",
        3: "12px",
        4: "16px",
        6: "24px",
        8: "32px",
        12: "48px",
        16: "64px",
        24: "96px",
      },
      borderRadius: {
        card: "6px",
        input: "12px",
        panel: "8px",
        pill: "999px",
      },
      boxShadow: {
        sm: "var(--shadow-sm)",
        md: "var(--shadow-md)",
      },
      zIndex: {
        content: "var(--z-content, 0)",
        dropdown: "var(--z-dropdown, 100)",
        sticky: "var(--z-sticky, 200)",
        "drawer-backdrop": "var(--z-drawer-backdrop, 300)",
        drawer: "var(--z-drawer, 400)",
        toast: "var(--z-toast, 500)",
        tooltip: "var(--z-tooltip, 600)",
      },
      transitionTimingFunction: {
        out: "var(--ease-out)",
        spring: "var(--ease-spring)",
      },
      transitionDuration: {
        instant: "80ms",
        quick: "200ms",
        medium: "320ms",
      },
      screens: {
        bp900: "900px",
        bp1200: "1200px",
      },
      animation: {
        "fade-in": "fade-in 200ms var(--ease-out)",
        "turn-in": "turn-in 200ms var(--ease-out)",
        "skeleton-pulse": "skeleton-pulse 0.8s ease-in-out infinite",
        "cursor-blink": "cursor-blink 800ms steps(2, jump-none) infinite",
        "spinner-pulse": "spinner-pulse 0.6s ease-in-out infinite",
      },
      keyframes: {
        "fade-in": {
          from: { opacity: "0" },
          to: { opacity: "1" },
        },
        "turn-in": {
          from: { opacity: "0", transform: "translateY(4px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "skeleton-pulse": {
          "0%, 100%": { opacity: "0.3" },
          "50%": { opacity: "0.5" },
        },
        "cursor-blink": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0" },
        },
        "spinner-pulse": {
          "0%, 100%": { opacity: "0.4" },
          "50%": { opacity: "0.8" },
        },
      },
    },
  },
  plugins: [
    function ({ addVariant }) {
      addVariant("hoverFine", "@media (hover: hover) and (pointer: fine) { &:hover }");
      addVariant("group-hoverFine", "@media (hover: hover) and (pointer: fine) .group:hover");
    },
  ],
};
