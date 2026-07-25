# Aletheia Frontend — Implementation Status

**Current Phase:** Final — Auth alignment + Real Connection Graph
**Next Task:** Verify end-to-end with Docker stack running

## Completed

- [x] **DESIGN.md visual rebuild (v2.0)**
  - Bronze/parchment palette (`--brand: #8B5E3C`, `--accent-truth: #C49A6C`) replaces forest green
  - Geist replaces Inter for UI chrome
  - Living Canvas: Canvas 2D, 60-80 nodes, spring mouse attraction, 30fps rAF, battery-aware
  - Custom cursor: `motion` useSpring, bronze dot, gold on input, ghost trail, `mix-blend-mode: difference`
  - Connection Graph: SVG panel below event timeline, 12-20 nodes, shapes per source
  - shadcn/ui: Dialog, DropdownMenu, Tooltip, ScrollArea, Popover adopted
  - `hoverFine` Tailwind variant gates all hover states
  - `bp900` / `bp1200` custom Tailwind screens
  - `--ease-spring` for cursor/card micro-interactions only
  - Input: 12px radius, bronze arrow submit, `translateY(-2px)` lift on focus
  - Empty state: `clamp(96px,12vw,144px)` wordmark, staggered entrance, "She knows." in gold italic
  - Floating header: hairline on scroll, no permanent top bar
  - LeftRail: overlay-only shadcn Dialog sheet, text-only turns with timestamps
  - RightSidebar: 0px in-flow when collapsed, slide-in at `bp1200` (1200px), Esc→closeCitation
  - DataSourcesHealth: three connector rows (Slack/Jira/GitHub), shared `/health` signal
  - Timeline: whole-row clickable, no "View source" link, `hoverFine`
  - CitationCard: bronze icons, 2-line clamp, `data-cursor="hover"`, `scale(0.98→1.0)` spring
  - ConnectionGraph: SVG, shapes per source, hover highlights node + edges + citation
  - `CursorDot`: `position: fixed`, bronze, gold on typing, trail ghost dots, disabled on touch + reduced-motion

- [x] **PRD v1.2 spec refinements applied**
  - Input: `autocomplete`, `name`, `inputmode`, `type` attributes
  - Stagger entrance delay compressed (80ms → 60ms)
  - Turn entrance: opacity + translateY animation spec
  - Answer reveal cap: first-turn-only cosmetic pacing
  - Skeleton pulse timing (0.8s, 0.3→0.5 calmer)
  - StreamingCursor blink: `steps(2)` sharp terminal blink
  - Timeline: `Intl.DateTimeFormat`, `font-variant-numeric: tabular-nums`
  - Dark mode: `color-scheme: dark`, `meta[name=theme-color]`
  - Typography: `text-wrap: balance` on headings
  - Easing curve: `cubic-bezier(0.16, 1, 0.3, 1)`
  - `transition: all` banned
  - Hover states: `hoverFine` Tailwind variant gates all hover states
  - `:focus` → `:focus-visible` throughout
  - Button active: `transform: scale(0.95)` + inset shadow
  - Timeline marker: `transform: scale(1.17)` (GPU)
  - Semantic z-index via CSS custom properties (`--z-*`)
  - Skip-to-main-content link
  - Icon-only buttons: `aria-label` mandate
  - Heading hierarchy: `<h2>` questions, `<h3>` sections, `<p>` answers
  - Reduced motion: comprehensive animation disable list
  - Drawer `overscroll-behavior: contain`
  - Font preconnect/preload
  - Truncation spec: `-webkit-line-clamp`, `text-overflow: ellipsis`
  - Named animations: `cursor-blink`, `spinner-pulse`, `skeleton-pulse`
  - Dark mode contrast ratios documented (§9.2b)
  - event_title heading spec (§5.3)

- [x] **Frontend scaffold — Vite + React 18 + TypeScript strict**
  - `@tanstack/react-query` for `/ask` + `/health`
  - `zustand` for UI state (theme, sidebar, thread, JWT)
  - shadcn/ui (Dialog, DropdownMenu, Tooltip, ScrollArea, Popover) + `@base-ui/react`
  - `motion` library for custom cursor spring physics
  - `lucide-react` icons
  - Tailwind CSS with PRD design tokens
  - Fontsource: Newsreader (400/400-italic/500/600), Geist (400/500/600), JetBrains Mono (400/500)
  - `@fontsource/geist` via CSS variable for Geist Variable

- [x] **API layer**
  - `POST /ask` with `conversation_id`, `top_k`, `AbortController` timeout (60s)
  - `GET /health` with `status`/`checks` parsing
  - Demo JWT minting (pure-JS HMAC-SHA256, `VITE_JWT_SECRET`)
  - External URL builder: Jira (`VITE_JIRA_BASE_URL`), GitHub (`VITE_GITHUB_REPO`)
  - `Intl.DateTimeFormat` for all timestamps

- [x] **Components**
  - `FloatingHeader` — wordmark, theme toggle, user switcher trigger, hairline on scroll
  - `LeftRail` — overlay-only shadcn Dialog sheet, session-thread turns with timestamps
  - `RightSidebar` — desktop panel (`bp1200` 1200px) + mobile shadcn Dialog drawer
  - `DataSourcesHealth` — three connector rows (Slack/Jira/GitHub), shared `/health` signal
  - `CitationDetail` — 480px drill-down with gold wash, external links, metadata list
  - `CitationCard` — 280px compact, bronze icons, 2-line clamp, hoverFine + scale spring
  - `CitationStrip` — horizontal scroll, one card per `sources[]`, no visible "Sources" heading
  - `Timeline` — terracotta rail, event_title heading, whole-row clickable, `hoverFine`
  - `ConnectionGraph` — SVG panel, 12-20 nodes, shapes per source, hover highlights
  - `EmptyState` — 38vh, `clamp(96px,12vw,144px)` wordmark, staggered entrance, "She knows." in gold italic
  - `ChatInput` — 12px radius, bronze arrow, Enter submits, Shift+Enter newline
  - `AnswerBody` — paragraph-per-`<p>`, sentence-level reveal, StreamingCursor edge, 24px paragraph spacing
  - `AnswerSkeleton` — 3-line pulse (calmer 0.3→0.5)
  - `PendingTurn` — skeleton / timeout / error with Retry
  - `TurnItem` — Cases A/B/C, reveal-cap frozen at mount, ConnectionGraph after Timeline
  - `UserSwitcher` — shadcn DropdownMenu, demo dropdown with `setDemoUser` + JWT reset
  - `Avatar` — 28px circle, initials, parchment bg, bronze text
  - `ToastHost` — portal, 4s auto-dismiss, z-toast
  - `LivingCanvas` — Canvas 2D, 60-80 nodes, mouse spring attraction, 30fps, battery-aware
  - `CustomCursor` — motion useSpring, bronze dot, gold on typing, ghost trail, disabled on touch + reduced-motion

- [x] **Answer delivery**
  - `Intl.Segmenter` sentence chunking (graceful fallback)
  - 45ms chunk pace, 10s flush guard
  - `aria-live="polite"`, `aria-hidden` on unrevealed chunks
  - StreamingCursor at reveal edge
  - Reveal cap: first turn only, frozen via `useState` initializer
  - Reduced motion: all visible immediately

- [x] **Responsive**
  - `bp1200` (1200px): right sidebar as in-flow panel (320px/480px)
  - <1200px: right sidebar as shadcn Dialog overlay drawer
  - `bp900` (900px): left rail accessible via header menu
  - <768px: single column, left/right rails via header menu
  - `Cmd+\` left rail, `Cmd+.` right sidebar, `/` or `Cmd+K` focus input, Esc→closeCitation→sidebar

- [x] **Auth**
  - `VITE_DEMO_MODE=true`: demo user switcher, client-side JWT minting
  - `VITE_DEFAULT_JWT`: production/non-demo JWT bootstrap
  - `AuthRequiredCard` when no JWT and non-demo mode
  - Session storage for thread + `conversation_id`, localStorage for JWT + theme

- [x] **JWT secret alignment** — `VITE_JWT_SECRET=dev-secret` matches backend `JWT_SECRET=dev-secret`; tracked in `.env.example`
- [x] **Explicit API URL** — `VITE_API_URL=http://localhost:8000` set in `.env` and `.env.example`
- [x] **Real Connection Graph** — replaced synthetic edge generation with `GET /events/{event_id}/graph`
- [x] **Graph RBAC filtering** — inaccessible chunks never appear as nodes
- [x] **Honest sparse graphs** — render ≥1 real edge, suppress only isolated event node

## Pending

- [ ] **End-to-end verification** — `POST /ask` + `GET /health` with running backend (Qdrant, Neo4j, Postgres)
- [ ] **Backend integration test** — RBAC demo: engineering_user vs hr_user vs admin_user
- [ ] **Event reconstruction test** — `timeline[].from_timeline === true` trigger
- [ ] **SSE streaming (v1.1)** — `/ask/stream` endpoint + `EventSource` integration
- [ ] **Entity chips (v1.1)** — `entities[]` rendering below timeline/citation strip
- [ ] **Per-connector status (v1.1)** — `/sources/status` + per-connector sidebar rows with real status

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-06-28 | Client-side JWT minting via pure-JS HMAC-SHA256 | Avoids SubtleCrypto async overhead for one-shot token creation; only used in `VITE_DEMO_MODE=true` builds |
| 2026-06-28 | `useState` initializer to freeze `revealEnabled` | Prevents `revealCapUsed` store flip from killing in-progress reveal on turn 0 |
| 2026-06-29 | Bronze/parchment replaces forest green | DESIGN.md §4 reasoning ("old instruments, scientific equipment, patina") is product-specific, not generic AI aesthetic |
| 2026-06-29 | Geist replaces Inter for UI chrome | Two independent skills (minimalist-ui, high-end-visual-design) ban Inter as overused in AI products |
| 2026-06-29 | Living Canvas + custom cursor + Connection Graph | DESIGN.md makes the case: canvas = "this isn't just a chatbot" moment; cursor = precision; graph = cross-source linking differentiation |
| 2026-06-29 | Three connector health rows (shared signal) | Visual differentiation; honest caveat documented; real per-connector status in v1.1 |
| 2026-06-29 | shadcn/ui for Dialog, DropdownMenu, Tooltip, ScrollArea, Popover | Accessible Radix-based primitives, we own all styling |
| 2026-06-29 | `motion` library for cursor spring physics | emil-design-eng skill: "NEVER use useState for continuous mouse values — use useSpring" |
| 2026-06-29 | `hoverFine` Tailwind variant | Gates all hover states behind `@media (hover: hover) and (pointer: fine)` — prevents sticky-hover on touch |
| 2026-06-29 | `--ease-spring` for cursor/card micro-interactions only | Spring for content reveal banned; CSS animations outperform JS under load |
| 2026-07-06 | Aligned `VITE_JWT_SECRET` and `JWT_SECRET` defaults to `dev-secret` in tracked `.env.example` files | Root-cause fix for silent JWT mismatch; makes the coupling visible where future edits are likely |
| 2026-07-06 | Connection Graph returns raw relationship types (`PART_OF`, `RELATED_TO`) only | Avoids uncalibrated inferred categories; frontend can style on raw type without a backend model change |

## Bugs

| Date | Bug | Fix |
|------|-----|-----|
| 2026-06-28 | `revealCapUsed` flipped after `addTurn` caused mid-reveal kill | Capture `revealEnabled` in `useState` initializer inside TurnItem |
