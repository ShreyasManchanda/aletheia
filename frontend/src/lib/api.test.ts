import { describe, expect, it, vi, afterEach } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
});

describe("fetchHealth", () => {
  it("marks non-2xx responses as unhealthy when body parses", async () => {
    vi.stubEnv("VITE_API_URL", "http://health.test");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
        json: async () => ({
          status: "healthy",
          checks: {
            qdrant: { status: "error", message: "down" },
            redis: { status: "ok", message: "ok" },
            postgres: { status: "ok", message: "ok" },
            neo4j: { status: "ok", message: "ok" },
            documents: { status: "ok", message: "ok" },
          },
        }),
      }),
    );
    const { fetchHealth } = await import("./api");
    const health = await fetchHealth();
    expect(health.status).toBe("unhealthy");
  });
});
