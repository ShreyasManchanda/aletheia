import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "path";

function denyProdJwtSecret() {
  return {
    name: "deny-prod-jwt-secret",
    configResolved(config: { command: string; mode: string }) {
      if (config.command !== "build" || config.mode !== "production") return;
      if (!process.env.VITE_JWT_SECRET) return;
      // Demo builds may still mint client-side; warn but don't break local workflows.
      if (process.env.VITE_DEMO_MODE === "true") {
        console.warn(
          "[aletheia] VITE_JWT_SECRET is set for a production build with VITE_DEMO_MODE=true — " +
            "the demo secret will be bundled. Unset VITE_JWT_SECRET for real production deploys.",
        );
        return;
      }
      throw new Error(
        "VITE_JWT_SECRET must not be set for non-demo production builds.",
      );
    },
  };
}

export default defineConfig({
  plugins: [react(), denyProdJwtSecret()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/ask": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
  test: {
    environment: "node",
    include: ["src/**/*.{test,spec}.{ts,tsx}"],
  },
});
