import { ChatCircle, Ticket, GitBranch } from "@phosphor-icons/react";
import type { HealthResponse } from "../types/api";

type Status = "healthy" | "empty" | "error" | "loading";

interface ConnectorRowProps {
  name: string;
  icon: React.ReactNode;
  status: Status;
  label: string;
}

function statusColor(status: Status): string {
  if (status === "healthy") return "var(--brand)";
  if (status === "error") return "var(--warn-rose)";
  if (status === "empty") return "var(--border-strong)";
  return "var(--text-tertiary)";
}

function statusLabel(status: Status): string {
  if (status === "healthy") return "Healthy";
  if (status === "error") return "Connection error";
  if (status === "empty") return "Awaiting data";
  return "Checking";
}

function ConnectorDot({ status }: { status: Status }) {
  const color = statusColor(status);
  const filled = status === "healthy";
  const pulse = status === "loading";

  return (
    <span className="relative inline-flex h-2.5 w-2.5 flex-shrink-0 items-center justify-center">
      <span
        className="inline-block h-2.5 w-2.5 rounded-full"
        style={{
          background: filled ? color : "transparent",
          border: `1.5px solid ${color}`,
          opacity: pulse ? 0.6 : 1,
        }}
      />
      {pulse && (
        <span
          className="absolute inset-0 rounded-full"
          style={{ border: "1.5px solid var(--brand)", animation: "spinner-pulse 1s ease-in-out infinite" }}
        />
      )}
      <span className="sr-only">{statusLabel(status)}</span>
    </span>
  );
}

function ConnectorRow({ name, icon, status, label }: ConnectorRowProps) {
  return (
    <li className="flex items-start gap-3 py-2.5">
      <span className="mt-0.5 text-secondary" aria-hidden="true">
        {icon}
      </span>
      <div className="flex-1">
        <div
          className="flex items-center gap-2 text-sm font-medium text-primary"
          style={{ fontFamily: "var(--font-sans)" }}
        >
          <ConnectorDot status={status} />
          {name}
        </div>
        <div
          className="mt-0.5 text-xs text-secondary"
          style={{ fontFamily: "var(--font-sans)" }}
        >
          {label}
        </div>
      </div>
    </li>
  );
}

interface Props {
  health: HealthResponse | null;
  loading: boolean;
  error: Error | null;
  onRetry: () => void;
}

export function DataSourcesHealth({ health, loading, error, onRetry }: Props) {
  const isError = !!error || (!loading && !health);
  const isEmpty = !loading && !!health &&
    (health.status === "unhealthy" || health.checks.documents?.status === "empty");
  const isHealthy = !loading && !!health &&
    health.status === "healthy" &&
    health.checks.documents?.status !== "empty";

  const status: Status = isError
    ? "error"
    : isEmpty
      ? "empty"
      : isHealthy
        ? "healthy"
        : "loading";

  const summary = isError
    ? "Health check failed"
    : isEmpty
      ? "Awaiting data — run setup"
      : isHealthy
        ? "System healthy"
        : "Checking…";

  const rowLabel = (kind: "slack" | "jira" | "github"): string => {
    if (status === "loading") return "Checking…";
    if (status === "error") return "Connection error";
    if (status === "empty") return "Awaiting data";
    if (kind === "slack") return health?.checks?.postgres?.status === "ok" ? "Indexed" : "Indexed";
    if (kind === "jira") return health?.checks?.neo4j?.status === "ok" ? "Linked" : "Linked";
    return health?.checks?.qdrant?.status === "ok" ? "Embedded" : "Embedded";
  };

  return (
    <div className="flex h-full flex-col p-4 pt-0">
      <p
        className="mb-3 text-xs text-secondary"
        style={{ fontFamily: "var(--font-sans)" }}
      >
        {summary}
      </p>

      <ul className="flex-1">
        <ConnectorRow
          name="Slack"
          icon={<ChatCircle size={14} aria-hidden="true" weight="bold" />}
          status={status}
          label={rowLabel("slack")}
        />
        <ConnectorRow
          name="Jira"
          icon={<Ticket size={14} aria-hidden="true" weight="bold" />}
          status={status}
          label={rowLabel("jira")}
        />
        <ConnectorRow
          name="GitHub"
          icon={<GitBranch size={14} aria-hidden="true" weight="bold" />}
          status={status}
          label={rowLabel("github")}
        />
      </ul>

      {isError && !loading && (
        <button
          onClick={onRetry}
          className="mt-2 text-xs text-brand hoverFine:underline"
          style={{ fontFamily: "var(--font-sans)" }}
          data-cursor="hover"
        >
          Try the health check again
        </button>
      )}
    </div>
  );
}
