import { create } from "zustand";
import type { AskResponse } from "../types/api";
import { mintDemoJwt, decodeJwtSub } from "../lib/jwt";

export type Theme = "light" | "dark";

const DEMO_USERS: string[] = ["engineering_user", "hr_user", "admin_user"];
const THEME_KEY = "aletheia:theme";
const JWT_KEY = "aletheia:jwt";
const THREAD_KEY = "aletheia:thread";
const REVEAL_CAP_KEY = "aletheia:revealCapUsed";

export interface PersistedTurn {
  id: string;
  response: AskResponse;
  revealComplete: boolean;
  ts: number;
}

interface PersistedThread {
  conversationId: number | null;
  turns: PersistedTurn[];
}

export interface UIState {
  theme: Theme;
  toggleTheme: () => void;

  jwt: string | null;
  userId: string | null;
  demoMode: boolean;
  setDemoUser: (sub: string) => void;
  clearJwt: () => void;

  thread: PersistedTurn[];
  conversationId: number | null;
  addTurn: (r: AskResponse, revealComplete: boolean) => void;
  setTurnRevealComplete: (id: string) => void;
  newConversation: () => void;
  loadPersistedThread: () => void;
  turnIdByIndex: (i: number) => string | null;

  leftRailOpen: boolean;
  toggleLeftRail: () => void;
  setLeftRail: (open: boolean) => void;

  rightSidebarOpen: boolean;
  rightSidebarMode: "health" | "citation";
  selectedChunkId: string | null;
  toggleRightSidebar: () => void;
  setRightSidebar: (open: boolean) => void;
  openCitation: (chunkId: string) => void;
  closeCitation: () => void;

  revealCapUsed: boolean;
  markRevealCapUsed: () => void;
}

function readPersistedThread(): PersistedThread | null {
  try {
    const raw = sessionStorage.getItem(THREAD_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as PersistedThread;
  } catch {
    return null;
  }
}

function writePersistedThread(t: PersistedThread): void {
  try {
    sessionStorage.setItem(THREAD_KEY, JSON.stringify(t));
  } catch {
    /* ignore quota errors */
  }
}

function initialTheme(): Theme {
  const stored = localStorage.getItem(THEME_KEY);
  if (stored === "light" || stored === "dark") return stored;
  return "light";
}

function initialRevealCapUsed(): boolean {
  try {
    return sessionStorage.getItem(REVEAL_CAP_KEY) === "true";
  } catch {
    return false;
  }
}

function initialJwt(): { jwt: string | null; userId: string | null } {
  const demo = import.meta.env.VITE_DEMO_MODE === "true";
  const stored = localStorage.getItem(JWT_KEY);
  if (stored) {
    const sub = decodeJwtSub(stored);
    return { jwt: stored, userId: sub };
  }
  if (demo) {
    const sub = import.meta.env.VITE_DEFAULT_USER_ID ?? "engineering_user";
    try {
      const tok = mintDemoJwt(sub);
      localStorage.setItem(JWT_KEY, tok);
      return { jwt: tok, userId: sub };
    } catch {
      return { jwt: null, userId: null };
    }
  }
  const envJwt = import.meta.env.VITE_DEFAULT_JWT;
  if (envJwt) {
    const sub = decodeJwtSub(envJwt);
    return { jwt: envJwt, userId: sub };
  }
  return { jwt: null, userId: null };
}

const persisted = readPersistedThread();
const jwtInit = initialJwt();

export const useStore = create<UIState>((set, get) => ({
  theme: initialTheme(),
  toggleTheme: () =>
    set((s) => {
      const next: Theme = s.theme === "light" ? "dark" : "light";
      localStorage.setItem(THEME_KEY, next);
      return { theme: next };
    }),

  jwt: jwtInit.jwt,
  userId: jwtInit.userId,
  demoMode: import.meta.env.VITE_DEMO_MODE === "true",
  setDemoUser: (sub) => {
    if (!get().demoMode) return;
    try {
      const tok = mintDemoJwt(sub);
      localStorage.setItem(JWT_KEY, tok);
    } catch (e) {
      console.error(e);
      return;
    }
    // decision #5: omit conversation_id after switch
    const fresh: PersistedThread = { conversationId: null, turns: [] };
    writePersistedThread(fresh);
    set({ jwt: localStorage.getItem(JWT_KEY), userId: sub, thread: [], conversationId: null, revealCapUsed: false });
  },
  clearJwt: () => {
    localStorage.removeItem(JWT_KEY);
    set({ jwt: null, userId: null });
  },

  thread: persisted?.turns ?? [],
  conversationId: persisted?.conversationId ?? null,
  addTurn: (r, revealComplete) =>
    set((s) => {
      const turn: PersistedTurn = {
        id: `${r.conversation_id}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        response: r,
        revealComplete,
        ts: Date.now(),
      };
      const turns = [...s.thread, turn];
      const conv = r.conversation_id ?? s.conversationId;
      writePersistedThread({ conversationId: conv, turns });
      return { thread: turns, conversationId: conv };
    }),
  setTurnRevealComplete: (id) =>
    set((s) => {
      const thread = s.thread.map((t) => (t.id === id ? { ...t, revealComplete: true } : t));
      writePersistedThread({ conversationId: s.conversationId, turns: thread });
      return { thread };
    }),
  newConversation: () => {
    writePersistedThread({ conversationId: null, turns: [] });
    set({ thread: [], conversationId: null });
  },
  loadPersistedThread: () => {
    const p = readPersistedThread();
    if (p) set({ thread: p.turns, conversationId: p.conversationId });
  },
  turnIdByIndex: (i) => get().thread[i]?.id ?? null,

  leftRailOpen: false,
  toggleLeftRail: () => set((s) => ({ leftRailOpen: !s.leftRailOpen })),
  setLeftRail: (open) => set({ leftRailOpen: open }),

  rightSidebarOpen: false,
  rightSidebarMode: "health",
  selectedChunkId: null,
  toggleRightSidebar: () => set((s) => ({ rightSidebarOpen: !s.rightSidebarOpen })),
  setRightSidebar: (open) => set({ rightSidebarOpen: open }),
  openCitation: (chunkId) =>
    set({ rightSidebarOpen: true, rightSidebarMode: "citation", selectedChunkId: chunkId }),
  closeCitation: () => set({ rightSidebarMode: "health", selectedChunkId: null }),

  revealCapUsed: initialRevealCapUsed(),
  markRevealCapUsed: () => {
    try { sessionStorage.setItem(REVEAL_CAP_KEY, "true"); } catch {}
    set({ revealCapUsed: true });
  },
}));

export function applyThemeToDom(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  const meta = document.getElementById("theme-color-meta");
  if (meta) meta.setAttribute("content", theme === "dark" ? "#0F0D0A" : "#F5F0E8");
}

export function bootstrapAuth(): boolean {
  const s = useStore.getState();
  if (s.jwt) return true;
  // Non-demo requires VITE_DEFAULT_JWT
  const envJwt = import.meta.env.VITE_DEFAULT_JWT;
  if (!s.demoMode && !envJwt) return false;
  return !!s.jwt;
}

export function availableDemoUsers(): string[] {
  return DEMO_USERS;
}