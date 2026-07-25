export function AuthRequiredCard() {
  return (
    <div className="mx-auto mt-32 max-w-[480px] p-6 text-sm text-primary">
      <h2
        className="mb-3 text-base font-semibold"
        style={{ fontFamily: "var(--font-serif)" }}
      >
        Aletheia
      </h2>
      <p className="mb-4 text-secondary" style={{ fontFamily: "var(--font-sans)" }}>
        No JWT configured. Set{" "}
        <code
          className="rounded px-1 py-0.5 text-xs"
          style={{
            fontFamily: "var(--font-mono)",
            background: "var(--bg-surface)",
            color: "var(--brand)",
          }}
        >
          VITE_DEFAULT_JWT
        </code>{" "}
        or enable demo mode (
        <code
          className="rounded px-1 py-0.5 text-xs"
          style={{
            fontFamily: "var(--font-mono)",
            background: "var(--bg-surface)",
            color: "var(--brand)",
          }}
        >
          VITE_DEMO_MODE=true
        </code>
        ).
      </p>
    </div>
  );
}
