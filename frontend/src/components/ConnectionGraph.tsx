import { useMemo, useState, useEffect } from "react";
import { useQueries } from "@tanstack/react-query";
import type { AskResponse, EventGraphResponse, GraphNode } from "../types/api";
import { fetchEventGraph } from "../lib/api";
import { useStore } from "../store/useStore";
import { Eyebrow } from "./Eyebrow";

interface PositionedNode extends GraphNode {
  x: number;
  y: number;
  cited: boolean;
}

interface RenderEdge {
  source: string;
  target: string;
  relationship: string;
}

function sourceShape(type: string): string {
  switch (type) {
    case "event":
      return "hexagon";
    case "slack":
      return "circle";
    case "jira":
      return "rect";
    case "github":
      return "diamond";
    default:
      return "circle";
  }
}

function nodeColor(type: "event" | "slack" | "jira" | "github", cited: boolean): string {
  if (type === "event") return "var(--accent-terra)";
  if (cited) return "var(--brand)";
  return "var(--text-tertiary)";
}

function truncateLabel(label: string, max = 12): string {
  return label.length > max ? label.slice(0, max) + "…" : label;
}

function layoutGraph(
  graph: EventGraphResponse,
  citedIds: Set<string>,
): { nodes: PositionedNode[]; edges: RenderEdge[] } {
  const centerX = 200;
  const centerY = 120;

  const eventNode = graph.nodes.find((n) => n.type === "event");
  const chunkNodes = graph.nodes.filter((n) => n.type !== "event");
  const count = chunkNodes.length;

  const positioned: PositionedNode[] = [];

  if (eventNode) {
    positioned.push({ ...eventNode, x: centerX, y: centerY, cited: true });
  }

  if (count > 0) {
    const radius = Math.min(Math.max(count * 8, 70), 115);
    chunkNodes.forEach((node, i) => {
      const angle = (i / count) * 2 * Math.PI - Math.PI / 2;
      // Slight radius jitter to reduce overlap on dense rings.
      const r = radius + ((i % 3) - 1) * 10;
      positioned.push({
        ...node,
        x: centerX + Math.cos(angle) * r,
        y: centerY + Math.sin(angle) * r,
        cited: citedIds.has(node.id),
      });
    });
  }

  const edges = graph.edges.map((e) => ({
    source: e.source,
    target: e.target,
    relationship: e.relationship,
  }));

  return { nodes: positioned, edges };
}

function GraphSkeleton() {
  return (
    <div className="space-y-2" aria-hidden="true">
      <div className="skeleton-pulse h-4 rounded bg-border" style={{ width: "60%" }} />
      <div className="skeleton-pulse h-32 rounded bg-border" style={{ width: "100%" }} />
      <div className="skeleton-pulse h-4 rounded bg-border" style={{ width: "40%" }} />
    </div>
  );
}

function GraphError({ detail, onRetry }: { detail?: string; onRetry: () => void }) {
  return (
    <div
      className="rounded-card bg-surface"
      style={{ borderLeft: "3px solid var(--warn-rose)", padding: "16px 20px" }}
      role="alert"
    >
      <p
        className="font-semibold text-primary"
        style={{ fontFamily: "var(--font-sans)", fontSize: "14px" }}
      >
        Connection graph unavailable
      </p>
      {detail && (
        <p
          className="mt-1 text-tertiary"
          style={{ fontFamily: "var(--font-mono)", fontSize: "13px" }}
        >
          {detail}
        </p>
      )}
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 font-medium text-brand transition-colors duration-200 hoverFine:text-brand-hover"
        style={{ fontFamily: "var(--font-sans)", fontSize: "14px" }}
      >
        Retry
      </button>
    </div>
  );
}

interface Props {
  response: AskResponse;
  eventIds: string[];
  onSelectChunk: (chunkId: string) => void;
  onHoverChunk?: (chunkId: string | null) => void;
}

export function ConnectionGraph({ response, eventIds, onSelectChunk, onHoverChunk }: Props) {
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);
  const jwt = useStore((s) => s.jwt);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setPrefersReducedMotion(mq.matches);
    const handler = (e: MediaQueryListEvent) => setPrefersReducedMotion(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  const graphQueries = useQueries({
    queries: eventIds.map((eventId) => ({
      queryKey: ["event-graph", eventId],
      queryFn: () => fetchEventGraph(eventId, jwt ?? ""),
      enabled: !!jwt && !!eventId,
    })),
  });

  const allLoading = graphQueries.some((q) => q.isLoading);
  const anyError = graphQueries.find((q) => q.error);

  const refetch = () => graphQueries.forEach((q) => q.refetch());

  const mergedGraphData = useMemo(() => {
    const allResults = graphQueries
      .filter((q) => q.data != null)
      .map((q) => q.data!);
    if (allResults.length === 0) return null;

    const seenNodeIds = new Set<string>();
    const mergedNodes: GraphNode[] = [];
    const mergedEdges: { source: string; target: string; relationship: string }[] = [];
    const seenEdgeKeys = new Set<string>();

    for (const graph of allResults) {
      for (const node of graph.nodes) {
        if (!seenNodeIds.has(node.id)) {
          seenNodeIds.add(node.id);
          mergedNodes.push(node);
        }
      }
      for (const edge of graph.edges) {
        const key = `${edge.source}->${edge.target}`;
        if (!seenEdgeKeys.has(key)) {
          seenEdgeKeys.add(key);
          mergedEdges.push(edge);
        }
      }
    }

    return { event_id: allResults[0].event_id, nodes: mergedNodes, edges: mergedEdges };
  }, [graphQueries]);

  const graphData = mergedGraphData;
  const isLoading = allLoading;
  const error = anyError?.error ?? null;

  const citedIds = useMemo(() => new Set(response.sources.map((s) => s.chunk_id)), [response.sources]);

  const { nodes, edges } = useMemo(() => {
    if (!graphData) return { nodes: [] as PositionedNode[], edges: [] as RenderEdge[] };
    return layoutGraph(graphData, citedIds);
  }, [graphData, citedIds]);

  // Suppress only the true zero-edge case: an isolated event node with nothing to show.
  if (!isLoading && !error && edges.length === 0) return null;

  return (
    <section
      aria-label="Connection graph"
      className="mt-6 pt-4"
      style={{ maxWidth: 400, borderTop: "1px solid var(--border)" }}
    >
      <Eyebrow>Connected sources</Eyebrow>

      {isLoading && <GraphSkeleton />}

      {error && (
        <GraphError
          detail={error instanceof Error ? error.message : undefined}
          onRetry={() => refetch()}
        />
      )}

      {!isLoading && !error && graphData && (
        <svg
          viewBox="0 0 400 240"
          className="w-full"
          aria-hidden="true"
          style={{ overflow: "visible" }}
        >
          {/* Edges */}
          {edges.map((edge, i) => {
            const a = nodes.find((n) => n.id === edge.source);
            const b = nodes.find((n) => n.id === edge.target);
            if (!a || !b) return null;
            const isHighlighted = hoveredId === a.id || hoveredId === b.id;
            return (
              <line
                key={`${edge.source}-${edge.target}-${i}`}
                x1={a.x}
                y1={a.y}
                x2={b.x}
                y2={b.y}
                stroke={isHighlighted ? "var(--brand)" : "var(--border)"}
                strokeWidth={isHighlighted ? 1.5 : 0.75}
                strokeOpacity={isHighlighted ? 0.8 : edge.relationship === "PART_OF" ? 0.35 : 0.5}
                strokeDasharray={edge.relationship === "RELATED_TO" ? "3,3" : undefined}
              />
            );
          })}

          {/* Nodes */}
          {nodes.map((node) => {
            const shape = sourceShape(node.type);
            const color = nodeColor(node.type, node.cited);
            const isHov = hoveredId === node.id;
            const size = isHov ? 9 : node.type === "event" ? 8 : 7;
            const isChunk = node.type !== "event";

            return (
              <g
                key={node.id}
                role="button"
                tabIndex={isChunk ? 0 : -1}
                aria-label={
                  isChunk
                    ? `Source: ${node.label} (${node.type})`
                    : `Event: ${node.label}`
                }
                transform={`translate(${node.x}, ${node.y})`}
                onMouseEnter={
                  prefersReducedMotion
                    ? undefined
                    : () => {
                        setHoveredId(node.id);
                        if (isChunk) onHoverChunk?.(node.id);
                      }
                }
                onMouseLeave={
                  prefersReducedMotion
                    ? undefined
                    : () => {
                        setHoveredId(null);
                        if (isChunk) onHoverChunk?.(null);
                      }
                }
                onClick={() => isChunk && onSelectChunk(node.id)}
                onKeyDown={(e) => {
                  if (isChunk && (e.key === "Enter" || e.key === " ")) {
                    e.preventDefault();
                    onSelectChunk(node.id);
                  }
                }}
                style={{
                  cursor: prefersReducedMotion || !isChunk ? "default" : "pointer",
                  outline: "none",
                }}
              >
                {shape === "circle" && (
                  <circle
                    r={size}
                    fill={color}
                    opacity={node.cited || node.type === "event" ? 1 : 0.4}
                  />
                )}
                {shape === "rect" && (
                  <rect
                    x={-size}
                    y={-size}
                    width={size * 2}
                    height={size * 2}
                    rx={2}
                    fill={color}
                    opacity={node.cited ? 1 : 0.4}
                  />
                )}
                {shape === "diamond" && (
                  <polygon
                    points={`0,${-size} ${size},0 0,${size} ${-size},0`}
                    fill={color}
                    opacity={node.cited ? 1 : 0.4}
                  />
                )}
                {shape === "hexagon" && (
                  <polygon
                    points={Array.from({ length: 6 })
                      .map((_, i) => {
                        const a = (i / 6) * 2 * Math.PI - Math.PI / 2;
                        return `${Math.cos(a) * size},${Math.sin(a) * size}`;
                      })
                      .join(" ")}
                    fill={color}
                    opacity={1}
                  />
                )}
                {/* Label below node */}
                <text
                  y={size + 12}
                  textAnchor="middle"
                  fontSize={9}
                  fill={isHov ? "var(--text-primary)" : "var(--text-tertiary)"}
                  style={{ fontFamily: "var(--font-mono)", fontSize: "9px" }}
                >
                  {truncateLabel(node.label)}
                </text>
              </g>
            );
          })}
        </svg>
      )}

      {/* Legend */}
      {!isLoading && !error && graphData && (
        <div
          className="mt-3 flex flex-wrap items-center gap-4 text-xs text-tertiary"
          style={{ fontFamily: "var(--font-sans)" }}
        >
          <span className="flex items-center gap-1.5">
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <circle cx="5" cy="5" r="4" fill="var(--brand)" />
            </svg>
            Cited
          </span>
          <span className="flex items-center gap-1.5">
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <circle cx="5" cy="5" r="4" fill="var(--text-tertiary)" opacity={0.4} />
            </svg>
            Supporting
          </span>
          <span className="flex items-center gap-1.5">
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <rect x="1" y="1" width="8" height="8" rx="1" fill="var(--text-tertiary)" opacity={0.4} />
            </svg>
            Jira
          </span>
          <span className="flex items-center gap-1.5">
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <polygon points="5,1 9,5 5,9 1,5" fill="var(--text-tertiary)" opacity={0.4} />
            </svg>
            GitHub
          </span>
          <span className="flex items-center gap-1.5">
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <polygon
                points={Array.from({ length: 6 })
                  .map((_, i) => {
                    const a = (i / 6) * 2 * Math.PI - Math.PI / 2;
                    return `${5 + Math.cos(a) * 4},${5 + Math.sin(a) * 4}`;
                  })
                  .join(" ")}
                fill="var(--accent-terra)"
              />
            </svg>
            Event
          </span>
        </div>
      )}
    </section>
  );
}
