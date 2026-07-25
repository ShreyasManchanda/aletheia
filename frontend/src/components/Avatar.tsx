interface Props {
  userId: string;
}

export function Avatar({ userId }: Props) {
  const initials = userId
    .split(/[_\-\s]/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("")
    .slice(0, 2);

  return (
    <div
      className="flex h-7 w-7 items-center justify-center rounded-full text-xs font-medium text-brand"
      style={{ background: "var(--bg-surface)", fontFamily: "var(--font-sans)" }}
      aria-label={`User: ${userId}`}
    >
      {initials || "—"}
    </div>
  );
}
