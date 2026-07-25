export function AnswerSkeleton() {
  return (
    <div className="space-y-2" aria-hidden="true">
      <div className="skeleton-pulse h-4 rounded bg-border" style={{ width: "92%" }} />
      <div className="skeleton-pulse h-4 rounded bg-border" style={{ width: "78%" }} />
      <div className="skeleton-pulse h-4 rounded bg-border" style={{ width: "64%" }} />
    </div>
  );
}