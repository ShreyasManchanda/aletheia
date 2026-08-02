import { useEffect, useRef, useState, useCallback } from "react";
import { Routes, Route, Navigate, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { OliveBranch } from "./components/OliveBranch";
import { FogLayer } from "./components/FogLayer";
import { CustomCursor } from "./components/CustomCursor";
import { FloatingHeader } from "./components/FloatingHeader";
import { LeftRail } from "./components/LeftRail";
import { RightSidebar } from "./components/RightSidebar";
import { EmptyState } from "./components/EmptyState";
import { ChatInput } from "./components/ChatInput";
import { TurnItem, PendingTurn } from "./components/TurnItem";
import { ToastHost, toast } from "./components/ui/Toast";
import { AuthRequiredCard } from "./components/AuthRequiredCard";
import {
  useStore,
  applyThemeToDom,
  bootstrapAuth,
} from "./store/useStore";
import { ask, fetchHealth, AskTimeoutError, AskError } from "./lib/api";
import type { AskResponse } from "./types/api";

export function App() {
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const theme = useStore((s) => s.theme);
  const jwt = useStore((s) => s.jwt);
  const thread = useStore((s) => s.thread);
  const revealCapUsed = useStore((s) => s.revealCapUsed);
  const markRevealCapUsed = useStore((s) => s.markRevealCapUsed);
  const store = useStore();
  const authed = bootstrapAuth();

  // Apply theme to <html> + meta
  useEffect(() => {
    applyThemeToDom(theme);
  }, [theme]);

  // Health query (§5.7)
  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: () => fetchHealth(jwt ?? undefined),
    enabled: !!jwt,
    refetchInterval: 30_000,
  });

  // Pending /ask request state (not in TanStack because we want fine control + retry + timeout)
  const [pending, setPending] = useState<{
    query: string;
    status: "loading" | "error" | "timeout";
    error?: string | null;
  } | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  // Bumps on every new ask / dismiss / auth change so superseded responses
  // cannot overwrite the live pending state (that was locking the input).
  const askGenRef = useRef(0);

  const clearPending = useCallback(() => {
    askGenRef.current += 1;
    abortRef.current?.abort();
    abortRef.current = null;
    setPending(null);
  }, []);

  const runAsk = useCallback(
    async (query: string) => {
      const q = query.trim();
      if (!jwt || !q) return;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      const gen = ++askGenRef.current;
      setPending({ query: q, status: "loading" });
      try {
        const currentConvId = useStore.getState().conversationId;
        const res: AskResponse = await ask(
          { query: q, conversation_id: currentConvId ?? undefined },
          jwt,
          controller.signal,
        );
        if (gen !== askGenRef.current) return;
        store.addTurn(res, false);
        if (!revealCapUsed) markRevealCapUsed();
        setPending(null);
        // Strip ?q= from URL after successful submit
        if (searchParams.has("q")) {
          searchParams.delete("q");
          setSearchParams(searchParams, { replace: true });
        }
      } catch (e) {
        // Superseded by a newer ask / dismiss / user switch — ignore.
        if (gen !== askGenRef.current) return;
        if (e instanceof AskTimeoutError) {
          setPending({ query: q, status: "timeout" });
        } else if (e instanceof AskError) {
          if (e.status === 401) {
            toast("Session expired — please re-select demo user.");
            setPending({ query: q, status: "error", error: "Session expired" });
          } else {
            setPending({ query: q, status: "error", error: e.detail || `HTTP ${e.status}` });
          }
        } else if (e instanceof DOMException && e.name === "AbortError") {
          // Intentional abort only reaches here if gen still matches (rare);
          // treat as timeout so the input unlocks.
          setPending({ query: q, status: "timeout" });
        } else {
          setPending({ query: q, status: "error", error: (e as Error).message || "Network error" });
        }
      }
    },
    [jwt, revealCapUsed, searchParams, store, markRevealCapUsed, setSearchParams],
  );

  // Drop in-flight ask when demo user / JWT changes so the input never stays locked.
  const prevJwtRef = useRef(jwt);
  useEffect(() => {
    if (prevJwtRef.current === jwt) return;
    prevJwtRef.current = jwt;
    clearPending();
  }, [jwt, clearPending]);

  // Deep link /chat?q=... pre-fill
  const initialFromDeepLink = searchParams.get("q") ?? "";
  const [inputValue, setInputValue] = useState(initialFromDeepLink);
  useEffect(() => {
    if (searchParams.has("q")) setInputValue(searchParams.get("q") ?? "");
  }, [searchParams]);

  // Keyboard shortcuts §9.3
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      const typing = ["INPUT", "TEXTAREA"].includes(target?.tagName ?? "");
      if ((e.key === "/" && !typing) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) {
        e.preventDefault();
        focusChatInput();
      }
      if ((e.metaKey || e.ctrlKey) && e.key === ".") {
        e.preventDefault();
        store.toggleRightSidebar();
      }
      if ((e.metaKey || e.ctrlKey) && e.key === "\\") {
        e.preventDefault();
        store.toggleLeftRail();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [store]);

  const chatInputRef = useRef<HTMLInputElement>(null);
  const focusChatInput = useCallback(() => {
    chatInputRef.current?.focus();
  }, []);

  // Scroll-to-bottom after new turn added
  const mainScrollRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = mainScrollRef.current;
    if (!el) return;
    el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [thread.length, pending?.status]);

  // Active turn tracking (left rail highlight)
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  useEffect(() => {
    const el = mainScrollRef.current;
    if (!el || thread.length === 0) return;
    let ticking = false;
    const handler = () => {
      if (!ticking) {
        requestAnimationFrame(() => {
          let idx = 0;
          const tops = el.querySelectorAll<HTMLElement>("[data-turn-index]");
          tops.forEach((node) => {
            const i = Number(node.dataset.turnIndex);
            if (node.getBoundingClientRect().top - el.getBoundingClientRect().top < 80) idx = i;
          });
          setActiveIndex(idx);
          ticking = false;
        });
        ticking = true;
      }
    };
    el.addEventListener("scroll", handler, { passive: true });
    return () => el.removeEventListener("scroll", handler);
  }, [thread.length]);

  const jumpToTurn = useCallback((index: number) => {
    const node = mainScrollRef.current?.querySelector<HTMLElement>(
      `[data-turn-index="${index}"]`,
    );
    node?.scrollIntoView({ behavior: "smooth", block: "start" });
    setActiveIndex(index);
  }, []);

  if (!authed) {
    return (
      <>
        <FogLayer intensity={1.0} />
        <OliveBranch intensity={1.0} />
        <CustomCursor />
        <AuthRequiredCard />
        <ToastHost />
      </>
    );
  }

  const isEmpty = thread.length === 0 && !pending;
  const atmosphereIntensity = isEmpty ? 1.0 : 0.35;

  const layout = (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only"
        style={{ position: "absolute", left: 8, top: 8, zIndex: "var(--z-tooltip)" }}
      >
        Skip to main content
      </a>
      <div className="relative flex min-h-[100dvh] flex-col" role="application">
        <FloatingHeader onToggleLeftRail={() => store.toggleLeftRail()} onToggleRightSidebar={() => store.toggleRightSidebar()} />
        <div className="flex min-h-0 flex-1">
          <LeftRail onJumpToTurn={jumpToTurn} activeTurnIndex={activeIndex} />
          <main
            ref={mainScrollRef}
            id="main"
            className="scroll-area relative flex-1 overflow-y-auto"
            aria-label="Conversation"
          >
            <div className="mx-auto flex w-full flex-col px-4 py-6" style={{ maxWidth: 720 + 32 }}>
              {isEmpty ? (
                <EmptyState onPick={(q) => setInputValue(q)}>
                  <ChatInput
                    onSubmit={(q) => runAsk(q)}
                    loading={false}
                    initialValue={inputValue}
                    inputRef={chatInputRef}
                  />
                  <p className="mt-1 text-center">
                    <span
                      className="keyboard-hint"
                      title="Enter to submit · Shift+Enter for newline · cited answers only"
                      aria-label="Enter to submit, Shift+Enter for newline, cited answers only"
                    >
                      ⌘ ↵
                    </span>
                  </p>
                </EmptyState>
              ) : (
                <div className="space-y-12">
                  {thread.map((t, i) => (
                    <div key={t.id} data-turn-index={i}>
                      <TurnItem
                        turn={t}
                        store={store}
                        revealCapAvailable={i === 0 && !revealCapUsed}
                      />
                    </div>
                  ))}
                  {pending && (
                    <PendingTurn
                      query={pending.query}
                      status={pending.status}
                      errorMessage={pending.error}
                      onRetry={() => runAsk(pending.query)}
                      onDismiss={clearPending}
                    />
                  )}
                  <div className="px-4 py-3">
                    <ChatInput
                      onSubmit={(q) => runAsk(q)}
                      loading={pending?.status === "loading"}
                      initialValue={inputValue}
                      inputRef={chatInputRef}
                    />
                    <p className="mt-2 text-center">
                      <span
                        className="keyboard-hint"
                        title="Enter to submit · Shift+Enter for newline · cited answers only"
                        aria-label="Enter to submit, Shift+Enter for newline, cited answers only"
                      >
                        ⌘ ↵
                      </span>
                    </p>
                  </div>
                </div>
              )}
            </div>
          </main>
          <RightSidebar
            health={healthQuery.data ?? null}
            healthLoading={healthQuery.isLoading}
            healthError={healthQuery.error}
            onRetryHealth={() => queryClient.invalidateQueries({ queryKey: ["health"] })}
          />
        </div>
      </div>
      <ToastHost />
    </>
  );

  return (
    <>
      <FogLayer intensity={atmosphereIntensity} />
      <OliveBranch intensity={atmosphereIntensity} />
      <CustomCursor />
      <Routes>
        <Route path="/" element={<Navigate to="/chat" replace />} />
        <Route path="/chat" element={layout} />
        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    </>
  );
}