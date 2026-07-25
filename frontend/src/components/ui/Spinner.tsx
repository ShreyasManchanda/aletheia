export function Spinner({ size = 8, label = "Loading" }: { size?: number; label?: string }) {
  return (
    <span
      role="status"
      aria-label={label}
      className="spinner inline-block rounded-full bg-brand"
      style={{ width: size, height: size }}
    />
  );
}