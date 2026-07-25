# Aletheia — Frontend PRD

**Version:** 2.0
**Status:** Rebuild — DESIGN.md alignment
**Owner:** Engineering
**Last updated:** 2026-06-29

**Changelog (2.0):** DESIGN.md alignment — bronze/parchment palette replaces forest green (§8.1); Geist replaces Inter for UI chrome (§8.2); Living Canvas (Canvas 2D, 60-80 nodes, mouse interaction) added as ambient background; custom cursor (bronze dot with motion spring physics, gold on input, ghost trail) added; Connection Graph panel (SVG, 12-20 nodes) added below event timeline; shadcn/ui adopted for accessible primitives; wordmark scales to `clamp(96px, 12vw, 144px)`; empty state tagline → "Ask Aletheia" + "She knows."; three connector health rows (shared `/health` signal) replace single block; `hoverFine` Tailwind variant gates all hover states; `--ease-spring` for cursor/card micro-interactions only; mixed radius system (cards 6px, input 12px, panels 8px, pills 999px); input non-sticky; LeftRail overlay-only.

> **Backend alignment (v1):** Synchronous `POST /ask` JSON API. v1 ships without SSE streaming, `GET /conversations`, `/sources/status`, or `GET /chunks/:id`. See §11.6 for v1.1 backlog.
>
> **`/ask` response fields:** `timeline[]` and `sources[].created_at` are returned from `api/routes/ask.py` (see §11.3).

---

## Product Vision

Aletheia is not a chatbot. It is an instrument — the thing you reach for at 2am when the auth service is down, six people have partial context in three different tools, and you need the receipts before you page anyone else. The backend reconstructs company history from Slack, Jira, and GitHub using deterministic RBAC-aware retrieval, two-tier cross-reference linking, and pre-built event graphs. The frontend is where that capability becomes legible and trustworthy to a stressed senior engineer: a single reading column, prose that shows its work, citations you can verify in one click, and event timelines that read like a log — not another dark SaaS dashboard with a glowing input field floating over a gradient. Company knowledge, unconcealed.

---

## What it feels like

You type a question. For a moment, nothing — just a skeleton breathing in warm taupe. Then the answer appears, sentence by sentence, like it was written for you. Below it, the receipts: Jira ticket, Slack thread, PR. You did not have to ask six people. You click a citation card and the right panel opens — full chunk text, timestamp, score, a link to open in Jira. The health block you were not looking at is gone. This is the product working.

An incident query comes back with terracotta markers down the left margin. Timestamps in monospace. Each row is a moment in the sequence — not search results ranked by embedding distance, but a reconstruction. You scroll the timeline and hover a row; the marker scales slightly, an amber wash appears behind the text. You understand what happened before you finish reading the prose above. The interface did not announce that it is smart. It showed you the log.

You land on an empty screen. The wordmark is the only decoration — serif, deep green, forty pixels of quiet confidence. The input waits. Three example chips sit below, written the way engineers actually type at 2am. You press `/` and the cursor is already in the field. No tour, no mascot, no "Get started" button. A blank notebook, not a dashboard.

---

## What the product looks like

Four states define the product. Read them like screenshots in your head.

### (a) Factual answer with citations

> *Why did we switch from Datadog to Grafana?*
>
> According to a Jira ticket in the KAFKA project from late March, the team's cost review showed Datadog's bill growing roughly 40% year-over-year against flat traffic. Maya noted in #platform-eng that Grafana Cloud offered comparable coverage for their use cases with a projected 60% cost reduction. The decision was tracked through JIRA-2104 with a six-week migration timeline.
>
> **Citation strip:**
> [Ticket JIRA-2104] [MessageSquare #platform-eng · mar 22] [GitBranch PR #412]
>
> Prose answer in Newsreader 17px, left-aligned, max 720px. Citation cards below in a horizontal strip — parchment surface, taupe border, JetBrains Mono IDs, Inter metadata. No bracket `[1][2]` in the answer body. The answer is the hero; citations are the feature.

### (b) Event-mode timeline answer

> *auth service is down, what changed in the last 6 hours*
>
> Between 02:14 and 02:41 UTC, three changes touched the auth path: a rate-limit config merge in JIRA-2847, a deploy to prod-auth from PR #891, and an escalation thread in #incidents.
>
> **Event reconstruction** *(terracotta left border on the timeline block)*
>
> ```
> │
> ●  06.28.26 · 02:14 UTC   jira · JIRA-2847
> │  Rate limit threshold raised from 100 to 500 req/s — approved by @maya
> │
> ●  06.28.26 · 02:31 UTC   github · PR #891
> │  Deploy auth-service v2.4.1 to production
> │
> ●  06.28.26 · 02:41 UTC   slack · #incidents
> │  "auth 500s spiking since deploy" — @alex
> ```
>
> Terracotta rail, monospace timestamps, Newsreader bodies. Chrome appears only when `hasReconstructedTimeline(response)` — not merely because `timeline.length > 0`.

### (c) Empty state

```
                    Aletheia
         Company knowledge, unconcealed.

    ┌──────────────────────────────────────────┐
    │  Ask what happened...                    │
    └──────────────────────────────────────────┘

    auth service is down, what changed in the last 6 hours
    who approved the rate limit change on JIRA-2847
    every thread mentioning the kafka migration, go
```

Centered, max-width 600px, wordmark 38vh from top. Staggered opacity entrance: wordmark → tagline → input → chips. Parchment input, taupe border. The screen is mostly whitespace. Typography does the work.

### (d) Uncertainty response

> *What's the Q3 headcount plan for the Berlin office?*
>
> I couldn't find a clear record of that — it might be outside what I have access to.
>
> *(No citation strip. No "0 sources" label. No dashed placeholder. No terracotta border. Silence is correct — Case A per §5.2.)*

The answer carries the uncertainty. The UI does not add failure affordances where none belong.

---

## Design North Star

This section is permanent. It applies to every screen, every component, every future PR touching visuals.

### References (the taste, not the imitation)

Study these and understand *why* they work — not to copy them, but to understand the aesthetic standard:

- **popcorn.space** — warm off-white canvas, editorial serif headlines, copy that sounds like a human. The hero is the typography.
- **creative.inc** — dark void, serif as the only decoration. One visual element. Everything else is empty space.
- **claude.ai** — the interface disappears so the conversation is the product.
- **perplexity.ai** — citations feel like a feature, not a footnote. The answer is the hero.
- **vercel.com / equals.com** — extreme typographic confidence. Whitespace as a design decision.

### The slop ban (explicit and non-negotiable)

If any implementation contains any of these, it must be redesigned before merge:

- Gradient orbs, glowing blobs, or any gradient used decoratively
- Glassmorphism (frosted glass / backdrop-blur on cards)
- Dark background + neon accent color uniform look
- Abstract AI brain / neural network, connected-dots imagery
- "Powered by AI" badges, sparkle icons, or any AI-signaling decoration
- Centered hero with chat input floating over a gradient
- Card grids of 3+ identical cards to present features
- Spring physics, elastic easing, parallax, scroll-triggered reveals on content
- Any animation longer than 400ms

Exceptions (explicitly allowed):
- Custom cursor (bronze dot with spring physics, gold on input, ghost trail) — disabled under reduced-motion and touch
- Living Canvas (Canvas 2D ambient background, spring mouse attraction, 30fps) — disabled under reduced-motion
- `hoverFine` Tailwind variant gates all hover states behind `@media (hover: hover) and (pointer: fine)`

### The typography rule (binding)

- User reads it → Newsreader serif
- User operates it → Geist sans-serif
- ID, timestamp, code → JetBrains Mono
- Never the same font family for a headline and a button. Ever.

### The color discipline (binding)

Five colors. Each with exactly one role. No additions.

- `#8B5E3C` warm bronze — brand, buttons, focus rings, icons, custom cursor dot
- `#C49A6C` warm gold — accent truth, "She knows." tagline, citation card hover ring
- `#B5533C` terracotta — event timeline rail and markers only. Nowhere else.
- `#C77B7B` dusty rose — error states only
- `#F4EFE6` parchment — page background, surfaces (warm off-white)

If you want to add a color, use whitespace instead.
If you want to add a gradient, use flat color instead.
If you want to add a visual effect, remove it.

### The motion rule (binding)

Motion tells the user something changed. It does not delight them.

Allowed: opacity fade, border-color change, shadow shift on hover, marker scale(1.17), `--ease-spring` for cursor and card micro-interactions only (NOT content reveal)

Banned: spring/elastic for content reveal, parallax, scroll-jacking

### The layout rule (binding)

- Single centered reading column, max 720px
- 60%+ of screen must be content area, not chrome
- Left sidebar 240px navigation only
- Right sidebar for citation drill-down only
- Never more than 2 columns. If you need 3, redesign the hierarchy.

### The test (run before shipping any screen)

1. Could this be mistaken for a different AI product? → redesign
2. Does it look like a Figma SaaS template? → redesign
3. Would it feel at home in a design magazine? → keep going
4. Does typography do most of the visual work? → correct direction
5. Is there a gradient anywhere? → remove it

---

## 3. Product Pillars (How every screen should feel)

Every design decision should serve at least one pillar. These are not marketing bullets — they are the voice of the product.

### 1. Receipts always.

No claim without a citation. The UI makes citations feel like a feature, not a footnote.

**Sounds like:** "According to a Jira ticket in the KAFKA project from late March…" followed by clickable cards you can verify.

**Never sounds like:** "Based on my analysis of your data…" or "Here are some relevant sources:" with buried links.

**Good:** Citation strip appears after reveal completes — one card per source, monospace IDs, Inter metadata. Click opens drill-down with full chunk text.

**Bad:** Inline `[1][2]` superscripts, sparkle icons on sources, or a "Sources (3)" accordion hidden below the fold.

### 2. The story, not the snippets.

Event-mode answers feel like reading a log, not a search results page.

**Sounds like:** Prose summary, then a terracotta timeline with timestamps and source labels — only when `from_timeline === true`.

**Never sounds like:** "Here are the top 5 results for your query" or ranked cards with relevance scores front and center.

**Good:** "Between 02:14 and 02:41 UTC, three changes touched the auth path…" with a vertical rail of moments below.

**Bad:** A grid of identical citation cards pretending to be a timeline, or terracotta chrome on fallback `sources[:5]` rows.

### 3. Quiet under pressure.

Calm typography, warm palette, no anxious motion. The tool lowers the user's cortisol, not raises it.

**Sounds like:** Sentence-by-sentence reveal at 45ms — once per session on the first turn only. Parchment surfaces. Paper shadows, not floating glass cards.

**Never sounds like:** Pulsing "AI is thinking" orbs, elastic bounce animations, or a spinner that looks like it's panicking.

**Good:** Skeleton lines breathing in warm taupe. StreamingCursor blink at the reveal edge — terminal sharp, not breathing fade.

**Bad:** Full-screen loading overlay, parallax scroll, or motion longer than 400ms.

### 4. The system is honest about what it sees.

Empty results and permission boundaries surfaced, never hidden. (Low-confidence score UI deferred to v1.1 — see decision #7.)

**Sounds like:** "I couldn't find a clear record of that — it might be outside what I have access to." No citation strip. No apology theater.

**Never sounds like:** "I don't have enough information to answer confidently" with an empty sources widget, or fabricated citations.

**Good:** Case A silence when `total === 0` and uncertainty anchors match. Case B muted notice only for defensive ungrounded prose.

**Bad:** "0 sources found" label, dashed placeholder strip, or hiding RBAC boundaries behind generic errors.

---

### Scope (v1)

- Chat interface for factual and event-mode queries
- Prose answers with citation strip + drill-down (from `sources[]` in `/ask` response)
- Event timeline when at least one `timeline[]` row has `from_timeline === true` (see decision #11)
- Data-sources health block in right sidebar (from `GET /health`; single block in v1)
- Left rail: **single active conversation**, client-local; resets on refresh
- User switcher (demo mode) for the three-user RBAC narration
- Light + dark themes
- Desktop-first, responsive down to 768px
- Cosmetic answer reveal (sentence/paragraph pacing, §5.2) on sync `/ask` responses

### Explicitly out of scope (v1)

- Admin/setup wizard UI (LangGraph 6-phase setup → separate doc)
- Multi-tenant org switcher
- Mobile-native experience below 768px (degraded layout — see §10)
- User account settings, billing, team management
- Inline editing of indexed content
- Real-time collaborative chat
- SSE / server-sent streaming (v1.1 — see §5.2, §11.6)

### Design choices (deliberate)

- **Aletheia is an instrument, not a conversation partner.** It answers; it doesn't chat. No bubbles, no typing indicators from a persona, no "How can I help you today?" The layout is a document column, not a messenger thread.
- **Motion earns its place or it doesn't run.** We invest in reading-time craft: sentence-by-sentence answer reveal, calm entrance fades on the empty state, intentional hover depth on citations and timeline rows. We refuse onboarding theatrics, mascots, parallax, scroll-jacking, or decorative motion that raises cognitive load.
- **No suggestions without receipts.** Follow-up chips are **v1.1** at earliest (see §5.2). The UI will not offer prompts the system cannot ground in a citation.
- **System default pointer everywhere.** No global custom cursors, magnetic buttons, or hover trails. `cursor: pointer` on interactive receipts per §8.7 — and nowhere else that fights the instrument posture.

---

## 2. Users & Primary Jobs-to-be-Done

### 2.1 Primary persona — Senior Engineer / EM under pressure

Context: incident happened ~2 hours ago, partial information across Slack/Jira/PRs, needs to reconstruct the sequence and find the root cause without DMing six people.

**JTBDs:**
1. "Tell me what happened with [system X] yesterday between 14:00–18:00 UTC."
2. "Who decided we'd switch from [tool A] to [tool B] and why?"
3. "Show me every Slack thread that referenced JIRA-1234."
4. "What's the current state of [feature] — is it still blocked?"

### 2.2 Secondary persona — New hire onboarding

Context: just joined, needs context on past decisions without paging senior engineers.

**JTBDs:**
1. "Why does our deploy pipeline have this weird two-step gate?"
2. "What did the team try before settling on [current approach]?"

### 2.3 Tertiary persona — Interviewer / evaluator (demo context)

Context: 30 seconds to "get" the product. Needs to immediately see the citation discipline, RBAC differentiation, and event reconstruction quality.

**JTBD:** "Convince me this isn't just RAG-with-citations in a coat."

---

## 4. Information Architecture

One route (`/chat`), one active thread, two optional sidebars. The layout prioritizes the reading column — rails exist for navigation and citation drill-down, not to frame a dashboard.

### 4.1 Route map

```
/                          → redirect to /chat
/chat                      → active conversation (single thread in v1)
/chat?q=...                → deep link: pre-fill input with `q`, do not auto-submit (user edits or presses Enter)
```

No `/demo` route — user switcher lives in the top bar only when `VITE_DEMO_MODE=true` (§5.9).
No `/sources` or `/sources/:connectorId` routes in v1 (decision #8).

### 4.2 Persistent layout

**Desktop default (≥1200px, right sidebar collapsed):**

```
┌─────────────────────────────────────────────────────────────┐
│  [Logo] Aletheia                            [User] [Theme]  │  Top bar (48px)
├──────────┬──────────────────────────────────────────────────┤
│          │                                                  │
│  Left    │       Conversation / Answer Surface              │
│  Rail    │       (max-width 720px, centered)                  │
│  (240px) │       [prose answer] [citation strip] [timeline] │
│          │       [follow-up input]                            │
│  + New   │                                                  │
│  conv    │   ← no right column; answer uses full center     │
└──────────┴──────────────────────────────────────────────────┘
```

**Right sidebar open (320px panel or 480px citation drill-down — §5.5):**

```
├──────────┬─────────────────────────────┬──────────────┤
│  Left    │   Answer Surface (720 max)  │ Right (320)  │
│  (240)   │                             │ health or    │
│          │                             │ citation     │
└──────────┴─────────────────────────────┴──────────────┘
```

- Left rail collapsible to icon-only (56px) via toggle; **defaults open** at desktop (240px) — turn history matters during incidents
- Right sidebar: single panel — data-sources health by default; citation drill-down **replaces** panel content on card click (§5.5); Esc restores health view
- **Right sidebar width states (≥1200px):**
  - **Collapsed (default):** **0px** — no column reserved; answer surface centers in remaining width (left rail + center only)
  - **Open (health):** **320px** fixed panel; toggle via `Cmd+.` or citation click
  - **Open (citation drill-down):** **480px** per §5.5
  - Persist open/closed in UI state for the session after first open
- Right sidebar **defaults collapsed** at viewport **≥1200px** until the user opens it (`Cmd+.`) or clicks a citation card (then stays open for the session)
- Below 1200px viewport: right sidebar becomes a **drawer overlay** (not in-flow); still **0px in-flow width** when closed; opens as 320px (480px drill-down) sheet over content. Drawer and sidebar overlays set `overscroll-behavior: contain` on the scrolling panel to prevent body scroll behind the open drawer on mobile Safari.
- Below 900px viewport: left rail becomes overlay
- Below 768px: single column, rails accessible via top-bar menu

---

## 5. Core Screens — Detailed

### 5.1 Empty / new conversation state

This is the first thing a new engineer sees. It should feel like opening a blank notebook — not a dashboard. The wordmark is the only decoration. The input is waiting, not demanding. There is nothing here that isn't earning its place. A Living Canvas runs behind everything as the ambient visual metaphor.

**Layout:**

- Centered, max-width 600px, vertically **38vh** from top (editorial air — not rigid 1/3)
- Brand mark `Aletheia` in Newsreader serif, **`clamp(96px, 12vw, 144px)`** (`--text-hero`), bronze `--brand`, letter-spacing **-0.02em**
- Heading below wordmark in 20px Newsreader italic: *"Ask Aletheia"*
- Sub-heading in 14px Newsreader italic, warm gold `--accent-truth`: *"She knows."*
- Input field, 600px wide, parchment background, 1px warm taupe border, 56px tall, **Geist 16px** (UI chrome); **12px radius** (per mixed radius system §8.4); focused state: border → bronze `--brand` + inset shadow + `translateY(-2px)` lift (paper pressed — no outer glow). Input attributes: `autocomplete="off" name="query" inputmode="text" type="text"`; placeholder: "Ask Aletheia..."
- Below input: 3 example prompts as quiet chips (parchment surface, taupe border, 14px Geist, warm grey text):
  - "auth service is down, what changed in the last 6 hours"
  - "who approved the rate limit change on JIRA-2847"
  - "every thread mentioning the kafka migration, go"

**Entrance (on mount):**

- Staggered sequence: 0ms canvas (always alive) → 300ms wordmark name (`translateY(16px→0)`, 400ms ease-out) → 700ms "Ask Aletheia" heading → 900ms input → 1100ms "She knows." (gold, italic) → 1250-1450ms chips
- Disabled under `prefers-reduced-motion` (all elements visible immediately).

**Interaction:**

- Clicking a chip pre-fills the input but does not submit. User can edit then send.
- Pressing `/` or `Cmd+K` anywhere focuses the input.
- Pressing `Enter` submits. `Shift+Enter` newline.
- Custom cursor enters input area: dot scales + turns gold, trail activates

**What is NOT here:** no feature tour, no "watch a video," no animated illustration, no scroll-triggered section reveals.

---

### 5.2 Conversation / answer surface (the main screen)

This is where incidents get reconstructed. Not a chat thread — a document that grows downward. Each turn is a question in serif italic, then an answer that reveals like someone typing the report in real time. Citations land below like receipts on a desk. The column is 720px wide because that is how wide good prose should be.

**Multi-turn layout:** All Q&A turns in the active thread stack vertically in the main column inside a single scrollable region. Newest turn at the bottom; auto-scroll to the latest turn after each successful `/ask`. Clicking a turn in the left rail scrolls that turn into view (smooth scroll; instant when `prefers-reduced-motion`) — **does not re-run cosmetic reveal** (§5.2). No loading state on rail jump — turns are already rendered client-side.

**Canonical helpers** (use everywhere; do not mix `total` and `sources.length` in conditionals):

```ts
const hasSources = (r: AskResponse) => r.total > 0; // total === sources.length always
const hasReconstructedTimeline = (r: AskResponse) =>
  r.timeline.some((e) => e.from_timeline === true);
```

**Vertical structure of a single Q&A turn:**

```
[user question — left-aligned document style, 20px Newsreader italic (--text-lg), warm grey, max 720px]
(Prefer document-style left alignment over chat-bubble right alignment — matches the "instrument, not chat app" posture.)

[separator — 48px of vertical space between Q&A turns, no rule]

[answer body — left-aligned, 17px Newsreader regular, near-black, line-height 1.65,
 max-width 720px]

  Render response.answer verbatim. The LLM uses prose citations ("According to a
  Slack message in #incidents from March…") per api/prompts/system.md — do NOT
  parse or inject bracket [n] superscript chips. Do not change the system prompt.
  Preserve paragraph breaks: split on `\n\n` into separate `<p>` elements, or use
  a single block with `white-space: pre-wrap` — do not collapse newlines.
  Paragraph spacing: 24px between `<p>` elements. Apply `text-wrap: pretty`.

[muted notice — Case B only: "No sources retrieved for this answer." Geist 14px secondary]

[separator — 16px; omit when total === 0]

[citation strip — Case C only: total ≥ 1; horizontal scroll if >4, 14px Geist; no "Sources" label heading — strip only]

[separator — 32px; only when hasReconstructedTimeline(response)]

[separator — 32px; only when hasReconstructedTimeline(response)]

[event timeline — §5.3; only when hasReconstructedTimeline(response)]

[separator — 32px]

[suggested follow-ups — v1.1 only; omit in v1 to satisfy Design choices (deliberate)]
```

**Answer delivery (v1 vs v1.1):**

- **v1:** `POST /ask` returns the full `answer` string in one JSON response. Show a loading skeleton while waiting; on success, apply **required client-side reveal** (cosmetic only — not true streaming). v1 cosmetic reveal + `StreamingCursor` **is** the answer-delivery aesthetic; v1.1 SSE continues the same pacing and cursor — it only changes *when* text arrives, not *how* it looks.
- **Reveal chunking (v1 required):**
  1. Split `response.answer` on `\n\n` into paragraphs.
  2. For each paragraph: if `Intl.Segmenter` is available and the paragraph has more than one sentence, chunk with `{ granularity: 'sentence', locale: 'en' }`; otherwise reveal the paragraph as one unit.
  3. Do **not** use `.split('. ')` or other naive period splitting (breaks on `e.g.`, `approx.`, etc.).
  4. Pace **45ms** between chunks (paragraph or sentence). After **10s** elapsed reveal time, flush all remaining text immediately.
  5. If `Intl.Segmenter` is unavailable, reveal by paragraph only.
  6. Keep full answer text in the DOM (visibility/opacity per chunk) so copy/select works by end of reveal; do not inject text node-by-node into an empty container. Unrevealed chunks: `aria-hidden="true"` + visually hidden until their reveal step (§9.4).
   7. Show `StreamingCursor` (`▍`, deep green, 800ms steps(2, jump-none) — sharp terminal blink, not a breathing fade) at the reveal edge until complete.
- **Reveal runs once per turn:** Cosmetic reveal plays on **first successful render** of that Q&A turn only. Scrolling back, left-rail jump-to-turn, or re-mount from `sessionStorage` restore must **not** re-trigger reveal — show the completed turn immediately (answer + strip + timeline already visible).
- **Reveal cap per session:** The first Q&A turn in a browser session gets the full cosmetic reveal. All subsequent turns within the same conversation thread render instantly — no pacing, no cursor. This limits decorative motion exposure for users making repeated queries during incident response.
- **After reveal completes:** citation strip fades in (`opacity`, `--dur-quick`). If `hasReconstructedTimeline(response)`, timeline label + terracotta block fade in together (`--dur-quick`).
- **New turn entrance:** user question fades in on mount (`opacity 0→1` + `translateY(4px→0)` over `--dur-quick` (200ms) ease-out); then skeleton during `/ask`; then reveal sequence above (once).
- **v1.1:** Server-sent streaming via SSE (see §11.6). Same chunking granularity, cursor, and citation fade-in timing as v1 cosmetic reveal.
- During v1 loading: input disabled, submit shows spinner (no Stop button — nothing to cancel server-side). If `/ask` exceeds **60s**, show inline timeout card: *"This is taking longer than usual."* with Retry (same query + `conversation_id`).
- During v1.1 streaming: input disabled, "Stop" button appears (aborts client read).

**Reduce motion (`prefers-reduced-motion`):**
- No cursor blink, no reveal animation, no fade-in translate. Full answer, citations, and timeline appear instantly.

**Uncertainty, zero sources, and citation strip visibility**

Primary signal is always structural: `response.total` (equals `sources.length`). Do **not** classify which of the three system-prompt uncertainty categories applies — only distinguish **uncertainty-shaped** vs **substantive-shaped** answers when `total === 0`, using the canonical phrase anchors below.

**Canonical uncertainty anchors** (case-insensitive substring match on `response.answer`; from `api/prompts/system.md`):

- `"nothing in what i can see"`
- `"couldn't find a clear record"` or `"could not find a clear record"`
- `"outside what i have access to"`

Phrasing may vary slightly; match these anchors only — do not build open-ended "uncertainty classifiers."

#### Case A — `total === 0` + uncertainty anchors match

Covers system-prompt states 1–3 when retrieval returned nothing (RBAC-empty, no hybrid hits, outside scope).

| Element | Behavior |
|---|---|
| Answer | Render `response.answer` verbatim |
| Citation strip | **Hidden** — no strip, no "0 sources" label, no dashed placeholder |
| Muted notice | **None** — the answer text carries the uncertainty |
| Event chrome | **None** — no terracotta border, no "Event reconstruction" label (§5.3) |
| Timeline | Hidden |

A visible empty strip would read as "looked and found nothing worth showing" — a failure affordance. Silence is correct.

#### Case B — `total === 0` + no uncertainty anchors (defensive)

Edge case: LLM produced substantive-looking prose without retrieved chunks (should not happen if the system prompt is respected; handle defensively).

| Element | Behavior |
|---|---|
| Answer | Render `response.answer` verbatim |
| Citation strip | Hidden |
| Muted notice | **Show** one line below answer: *"No sources retrieved for this answer."* — Inter 14px `--text-secondary`, not an error, not dismissible |
| Event chrome | None |
| Timeline | Hidden |

#### Case C — `total ≥ 1` (normal v1)

| Element | Behavior |
|---|---|
| Answer | Render `response.answer` verbatim — including uncertainty prose if the model was given tangential chunks |
| Citation strip | **Show** — one card per `sources[]` entry (§5.4) |
| Weak `score` distribution | **No different UI in v1** — deferred to v1.1 decision #7 |
| Timeline | When `hasReconstructedTimeline(response)` only (§5.3) |

Retrieval surfaced receipts; show them even when the answer says the chunks do not answer the question.

**Rules (do not improvise):**

- **Never** replace the LLM answer with frontend-written uncertainty copy.
- **Never** show an empty citation strip or "0 sources" count when `total === 0`.
- **Never** apply event-mode chrome when `!hasReconstructedTimeline(response)`, even if `route === "event"` or `timeline.length > 0`.
- **Do** collapse the 16px separator before a hidden strip (no ghost gap).

**Typical pairings (informational):**

| Situation | `sources` | UI case |
|---|---|---|
| HR demo / RBAC-empty | `[]` + uncertainty anchors | A |
| No hybrid hits | `[]` + uncertainty anchors | A |
| Ungrounded LLM answer (defensive) | `[]` + substantive prose | B |
| Tangential chunks retrieved | `≥1` | C — strip shown |
| Normal answered query | `≥1` | C |

---

### 5.3 Event-mode answer (the X-factor view)

When the event graph is real, this screen should make an interviewer stop scrolling. Terracotta rail, monospace timestamps, prose bodies — it reads like an incident log someone already assembled for you. Not because we slapped an "AI timeline" badge on search results, but because `from_timeline === true` on at least one row. That is the X-factor view.

Event-mode UI applies **only when `hasReconstructedTimeline(response)`** — at least one `timeline[]` row with `from_timeline === true`. This flag is set only by `events/reconstructor.py` when documents are fetched via Neo4j `PART_OF` edges on real Event nodes.

**Why not `timeline.length > 0` alone:** `retrieval/pipeline.py` falls back to `sources[:5]` when no event graph exists. Those rows lack `from_timeline` and must **not** trigger terracotta chrome.

**When `hasReconstructedTimeline(response)`:**

Render prose answer + citation strip per §5.2 (Case C if `total ≥ 1`; Cases A/B if zero sources), then the structured timeline.

**Layout:**

```
[prose answer + citation strip — §5.2]

[optional "Event reconstruction" label + terracotta left border — only with reconstructed timeline]

[separator]

[Timeline — left-aligned, terracotta vertical rail — rows where from_timeline === true]
```

**When `route === "event"` but `!hasReconstructedTimeline(response)`:**

- Render §5.2 only (Cases A, B, or C per `total`)
- **No** terracotta border, **no** "Event reconstruction" label, **no** timeline block
- Treat as zero-results / unreachable event for this user (common in RBAC demo)

**Detection:** `hasReconstructedTimeline(response)` for all visual treatment; `route` and `entities[]` are informational only.

**Example timeline row:**

```
│
●  06.04.26 · 14:22 UTC   slack · #incidents
│  Body from timeline entry — **required** join to `sources[]` by `chunk_id` for display text
│  Whole row is clickable — opens citation drill-down
│
●  06.04.26 · 14:31 UTC   jira · JIRA-1834
│  …
```

**No "View source" link** in timeline rows — the entire row is the affordance.

**Timeline entry fields** (from `events/reconstructor.py`, enriched with `text` when merged in pipeline):

- `chunk_id`, `source`, `source_scope`, `created_at`, `event_id`, `event_title`, `from_timeline`
- **Required:** join every timeline row to `sources[]` by `chunk_id` for display text and citation drill-down target. Reconstructor rows often lack `text`; the join is not optional. If no matching source exists, show timestamp + source label only (no body prose).

**Event title heading:** When `event_title` is present on any `timeline[]` entry, render it as a heading above the timeline entries — Inter 14px semibold, `--text-secondary`. Read the title from the first reconstructed row carrying an `event_title`; a single heading represents the whole timeline block. Omit gracefully when absent — **no empty heading element** is rendered (do not emit a bare `<h3>` with no text content).

**Timeline rows to render:** Only entries where `from_timeline === true`. Omit fallback rows (`sources[:5]` without the flag) from the visual timeline even if present in `timeline[]`.

**Visual specifics:**

- Vertical rail: 1px solid terracotta `#B5533C`, left margin 24px
- Event markers: 12px filled circle, terracotta, centered on rail
- Timestamp + source label: 13px JetBrains Mono, warm grey — use `created_at` when present. All timestamps rendered via `Intl.DateTimeFormat` — locale-aware, no hardcoded format strings. `font-variant-numeric: tabular-nums` applied to all timeline timestamps for stable column alignment.
- Event body: 16px Newsreader regular, near-black, 1.55 line-height
- Row ends with citation card affordance (same strip component, compact)
- Hover on a row: amber background wash, terracotta marker `transform: scale(1.17)` — do not animate width or height, GPU only (per §8.7)
- "Event reconstruction" label + terracotta left border on the timeline block — **only when `hasReconstructedTimeline(response)`**
- **Dark mode only:** timeline block gets subtle rail glow `box-shadow: 0 0 12px rgba(214, 126, 92, 0.15)` on the terracotta rail container — not used in light mode

**Below the timeline:**

- **Connection Graph panel:** SVG, 12-20 nodes, force-directed layout. Node shapes: circles (Slack), squares (Jira), diamonds (GitHub). Bronze nodes = cited, warm grey = supporting. Hover highlights node + edges + corresponding citation card. Max 400px wide, within 720px column. Only shown when `hasReconstructedTimeline(response)`. Disabled under `prefers-reduced-motion` (static layout).
- Follow-up chips — **v1.1** (omit in v1)
- "Export timeline" — placeholder only, not implemented in v1

**Factual / general routes, or event route without reconstructed timeline:** §5.2 only — no event chrome.

---

### 5.4 Citation card (component)

Every claim in the answer lives or dies here. A citation card is not a footnote — it is a receipt you can pick up, read, and open in Jira. Compact in the strip; full chunk text in the sidebar. If this component feels cheap, the whole product feels like RAG-with-citations in a coat.

**Compact form (inline strip below answer):**

```
┌─────────────────────────────────────┐
│ [icon] JIRA-1234                    │
│ Checkout deploy fails on prod       │
│ #incidents · jun 4                  │
└─────────────────────────────────────┘
```

- 280px wide, auto height, parchment surface `#FAF7F0`, 1px taupe border, **6px radius** (matches §8.4 cards)
- Source-type icon (Lucide): `Ticket` (jira), `MessageSquare` (slack), `GitBranch` (github) — 16px, bronze `--brand`
- ID line: 14px JetBrains Mono, bronze `--brand`, bold — parse ticket key from `text` (e.g. `[KAFKA-1234]`) or use `source_doc_id`
- Title line: 14px Geist, near-black, max **2 lines** — first line of `text` truncated (after ID prefix if present); `-webkit-line-clamp: 2`
- Metadata line: 12px Geist, warm grey — `source_scope_name`, format `created_at` when present on `sources[]`
- **No `metadata` fields in v1** (status, pr_number, etc. not in API — parse `Status:` from Jira chunk text only if needed for display)
- **No low-confidence border in v1** — score shown in drill-down only; calibrated threshold UI is v1.1

**Hover / active:** per §8.7 — border darkens to deep green, `--shadow-md`, amber wash, `cursor: pointer`
**Click:** right sidebar switches from health block to citation detail (§5.5); opens right sidebar if collapsed

**No permission-denied stubs:** RBAC pre-filters at Qdrant — every item in `sources[]` is already permitted.

---

### 5.5 Source drill-down (right sidebar — citation view)

One click from answer to proof. Jira and GitHub links where we can construct them; honest silence for Slack in v1. The sidebar replaces the health block — no tabs, no stacked overlays. Verification should feel faster than opening six browser tabs.

**Panel behavior (decision #4):** One right sidebar panel, two modes:

1. **Default — data sources health** (§5.7)
2. **Citation detail** — replaces health content when a citation card is clicked

Close (×), click outside (**drawer** breakpoints only — §4.2), or `Esc` → restore health view. No tabs, no stacked in-panel overlay (health and citation detail never visible simultaneously).

When expanded to citation detail, panel width 320px → 480px.

**Content (from `sources[]` in `/ask` response):**

- Header: source-type Lucide icon + ID + close button (×)
- Title: first line of `text` (16px Newsreader)
- Metadata block (14px Inter, warm grey): `author_email`, `source_scope_name`, `created_at`, `chunk_index`, `score` (internal/debug OK in demo)
- **Full chunk content:** render `sources[].text`
- Amber wash on full chunk body in v1 (no `highlighted_span` offsets)
- **"Open in Jira" / "Open in GitHub"** — client-built URLs only (decision #9):
  - **Demo Jira:** `https://issues.apache.org/jira/browse/{ticket_key}` — parse key from chunk text or `source_doc_id`
  - **Demo/production GitHub:** `https://github.com/{GITHUB_REPO}/pull/{n}` or `/issues/{n}` — parse from `source_doc_id` (e.g. `apache/kafka_pr_882`) + `VITE_GITHUB_REPO` / `GITHUB_REPO`
  - **Production Jira:** `VITE_JIRA_BASE_URL/browse/{ticket_key}`
  - **Slack:** omit link in v1 (no workspace URL in payload)
- Long-term: `connector_credentials` + env vars (`JIRA_BASE_URL`, `GITHUB_REPO`, `SLACK_WORKSPACE_URL`)

**v1.1:** `GET /chunks/:id` for richer format and `highlighted_span`; Qdrant `metadata` on payload if schema approved.

---

### 5.6 Left rail — single active conversation

The left rail is turn history for the current incident thread — not a conversation inbox. During a 2am page, you need to jump back to an earlier question without re-running retrieval. One active thread, client-local, resets on refresh. No fake multi-conversation chrome in v1.

**v1 (decision #10):** Client-local **single active thread** — not a multi-conversation history list.

- Store current Q&A turns in memory / `sessionStorage` for the browser session (key: `aletheia:thread`)
- Each turn record includes the full `/ask` response payload plus **`revealComplete: boolean`** — set `true` when cosmetic reveal finishes; on `sessionStorage` hydrate, render turns with `revealComplete === true` as fully visible (no re-animation)
- Persist `conversation_id` from `/ask` in `sessionStorage` alongside turns (same key namespace)
- **On page refresh:** rail resets to empty / new conversation; server-side Postgres threads remain but are not listed
- `GET /conversations` is **v1.1** — do not build a conversation list UI in v1

**Layout — overlay-only at all breakpoints:**

- Triggered by `Cmd+\` or left-edge hover zone (48px detection strip)
- **Shadcn Dialog** sheet from left, 280px wide, parchment surface
- Top: `+ New conversation` — clears client thread, omits `conversation_id` on next `/ask`
- Below: scrollable **turn list** for the current thread only (user question truncated ~40 chars + turn timestamp). Clicking a turn scrolls the main column to that turn (§5.2).
- No grouping headers ("Today / Yesterday") — single thread only
- Active turn: 2px bronze `--brand` left border stripe
- `Cmd+\` or click outside dismisses

**Server:** Postgres stores messages per `conversation_id` for multi-turn context (8-turn window). Frontend does not hydrate history from server on load.

---

### 5.7 Right sidebar — data sources health (default panel)

The right sidebar default shows three connector rows with one shared signal. Visual differentiation without per-connector precision we don't have yet. Honest: all three reflect the same `/health` aggregate today; real per-connector status comes in v1.1 via `GET /sources/status`.

**Connectors in scope:** Slack, Jira, GitHub only.

**Data sources:**

- `GET /health` — overall status and `checks.documents`
- v1.1: `GET /sources/status` for real per-connector status with sync times and errors

**Default panel content — three connector rows:**

```
DATA SOURCES                         [⌃]

●  Slack
   system healthy

●  Jira
   system healthy

●  GitHub
   system healthy
```

Each row: source-type Lucide icon (Slack=MessageSquare, Jira=Ticket, GitHub=GitBranch) + connector name + 10px status dot + status text below.

When `/health` returns 503 or `documents: empty`:

```
○  Slack
   awaiting data

○  Jira
   awaiting data

○  GitHub
   awaiting data
```

**Status dot semantics (shared signal — all three rows reflect the same `/health` response):**

- Filled bronze ● — `status: healthy` and `documents: ok`
- Empty taupe ○ — `documents: empty` or unhealthy
- Dusty rose ⚠ — `/health` request failed

**Interaction:** Informational only in v1 — **no navigation**, no `/sources/:connectorId` (decision #8).

**v1.1:** Per-connector rows from `GET /sources/status` — real sync times and per-connector errors replace the shared signal.

---

### 5.8 Floating header (replaces Top bar)

No permanent top bar. A floating header appears on scroll via an IntersectionObserver sentinel — hairline border fades in, transparent background. Wordmark floats left; utilities float right. Nothing competes with the reading column.

- Height: auto, padding 12px 24px; no permanent background or border
- On scroll: 1px bottom border in warm taupe fades in (`opacity 0→1`, `--dur-quick`)
- Left: `Aletheia` wordmark, 18px Newsreader, bronze `--brand`. Clicking returns to `/chat`.
- Right cluster (right-aligned, 16px gap):
  - User switcher (demo mode only, see §5.9) — **shadcn DropdownMenu** trigger, minimal text
  - Theme toggle (Sun / Moon Lucide icons), 20px, warm grey
  - User avatar (28px circle, parchment bg, bronze text, initials) — **new Avatar component**
- No height reserved when scrolled to top — content starts at viewport edge

---

### 5.9 User switcher (demo mode)

The RBAC demo lives here: switch between three users and watch what disappears. Instant, not "let me log out and back in." Behind `VITE_DEMO_MODE=true` only — must not ship in production builds (§11.2). This is how an evaluator sees permission mirroring in thirty seconds.

**Behind a feature flag** (`VITE_DEMO_MODE=true` on frontend; backend `DEMO_MODE=true` enables shorter context windows). **Must not ship in production builds** — see §11.2 security rules.

- Renders in top bar as a dropdown: `Viewing as: [engineering_user ▾]` (no separate `/demo` route)
- Three pre-configured users per SPEC §19 / `scripts/demo.md`:
  - `engineering_user` — engineering channels and projects
  - `hr_user` — HR scopes only
  - `admin_user` — all scopes
- **v1 demo:** Client signs JWT with `VITE_JWT_SECRET` (must match backend `JWT_SECRET`); on switch:
  1. Mint new token with `{ "sub": "<user_id>" }`
  2. **Clear `conversation_id`** — never pass previous user's thread (decision #5)
  3. Clear client turn list / start fresh thread
  4. Toast: "Now viewing as [user_id] — RBAC and visible sources updated."

**Why this matters:** the three-user demo is the X-factor reveal. The switcher makes it instantaneous, not "let me log out and back in."

---

## 6. Component Inventory

| Component | Purpose | Notes |
|---|---|---|
| `Button` | Primary action | 3 variants: primary (green fill), secondary (green outline), ghost (no border) |
| `Input` | Text input | Parchment bg, taupe border, focus → green border + 1px inset shadow (§5.1), no outer glow |
| `Chip` | Example prompt only in v1 | Parchment surface, taupe border, hover → amber wash |
| `CitationCard` | Source receipt in strip below answer | §5.4 — primary citation UX |
| `CitationStrip` | Horizontal `sources[]` cards | One per retrieval source |
| `TimelineEntry` | Event-mode row | §5.3 — from `timeline[]` |
| `DataSourcesHealth` | Right sidebar default panel | §5.7 — single block |
| `TurnItem` | Active-thread turn in left rail | §5.6 |
| `Avatar` | User mark | Initials if no image, parchment bg, deep green text |
| `Toast` | Transient feedback | Bottom-right, parchment surface, 4s auto-dismiss |
| `Tooltip` | Hover info | Near-black bg, parchment text, 12px Inter, 200ms delay |
| `Badge` | Status / metadata | Small pill, lowercase, semantic color (green/brass/rose) |
| `StreamingCursor` | Answer reveal edge | v1 cosmetic reveal + v1.1 SSE — `▍` deep green, 1s blink; hidden under `prefers-reduced-motion` |
| `Spinner` | Loading | Soft pulsing dot, never a spinning circle |

---

## 7. Interaction States — Every Screen, Every State

For each major surface, the following states must be designed and built:

### 7.1 Chat input

- Idle, focused, typing, submitting (disabled + spinner), error (red ring + inline message below), **timeout** (60s — §5.2)
- v1.1 add: streaming (replaced with Stop button)

### 7.2 Answer

- Loading (skeleton: 3 lines of decreasing width in warm taupe `--border`, opacity pulse 0.3→0.6 over **0.8s** — first line slightly wider)
- **Revealing (v1 default)** — sentence/paragraph cosmetic reveal per §5.2 + `StreamingCursor`
- Reveal complete → citation strip fade-in; timeline fade-in when applicable
- v1.1: Streaming (same visual language; SSE data source + Stop button)
- Zero sources + uncertainty anchors (Case A): answer only, no strip, no notice
- Zero sources + substantive prose (Case B): answer + muted "No sources retrieved…" notice
- Sources present (Case C): answer + citation strip per §5.4
- Event route without reconstructed timeline: no event chrome (§5.3)
- Ask timeout (60s): inline card with Retry
- Error (parchment surface, dusty rose border, retry button: "Something broke retrieving this. [Retry]")
- v1.1: per-source low-confidence card borders (after RAGAS calibration)

### 7.3 Citation card

- Default, hover, active (sidebar showing citation detail — health hidden)

### 7.4 Data sources health block

- Healthy, awaiting data, health check error

### 7.5 Left rail (active thread)

- Empty (new conversation), populated (turns in current thread only)

---

## 8. Visual Design — Locked Specs

### 8.1 Color tokens

**Light mode:**

```css
--bg-page:        #F4EFE6;  /* warm parchment */
--bg-surface:     #FAF7F0;  /* cards, sidebar */
--bg-surface-2:   #EEE8DC;  /* hover, active rows */
--text-primary:   #1F1A14;  /* warm near-black */
--text-secondary: #5C5347;  /* warm grey */
--text-tertiary:  #8A8073;  /* lighter warm grey */
--border:         #D9D0BE;  /* warm taupe */
--border-strong:  #B8AC95;  /* darker taupe */

--brand:          #8B5E3C;  /* warm bronze */
--brand-hover:    #6D4930;  /* darker bronze */
--brand-soft:     rgba(139, 94, 60, 0.08);  /* subtle bronze wash for hover states */
--accent-truth:   #C49A6C;  /* warm gold — "She knows.", citation hover */
--accent-truth-bg:rgba(196, 154, 108, 0.10); /* gold wash */
--accent-terra:   #B5533C;  /* terracotta — timeline only */
--warn-rose:      #C77B7B;  /* errors, v1.1 low-confidence */
```

**Dark mode sets `color-scheme: dark` on `<html>` element. Additionally, `<meta name="theme-color">` updates on theme toggle — dark: `#1A1612`, light: `#F4EFE6`.**

```css
--bg-page:        #161C1A;  /* deep ink */
--bg-surface:     #1E2522;  /* lifted card */
--bg-surface-2:   #28302C;  /* hover */
--text-primary:   #E8E2D6;  /* warm parchment */
--text-secondary: #A8A092;  /* warm grey */
--text-tertiary:  #6E665A;  /* dim warm grey */
--border:         #2E3330;  /* subtle */
--border-strong:  #424842;

--brand:          #C49A6C;  /* bronze lifted for dark */
--brand-hover:    #D4AA7D;  /* lighter bronze */
--brand-soft:     rgba(196, 154, 108, 0.10);
--accent-truth:   #E8B96B;  /* gold lamp on dark */
--accent-truth-bg:rgba(232, 185, 107, 0.12);
--accent-terra:   #D67E5C;  /* warmed terracotta */
--warn-rose:      #C99090;  /* muted rose */
```

### 8.2 Typography

**Font roles — where each family applies**

| Family | Role | Use for | Never use for |
|---|---|---|---|
| **Newsreader** (serif) | Document voice | Answer body, user questions in the thread, event timeline row bodies, drill-down chunk prose, empty-state hero wordmark, "She knows." | Buttons, labels, sidebar chrome, metadata, inputs, toasts, nav |
| **Geist** (sans) | UI chrome | Floating header, sidebars, buttons, inputs, chips, citation strip card titles/metadata, tooltips, errors, health block | Long-form answer paragraphs |
| **JetBrains Mono** | Machine text | Ticket IDs, PR numbers, timestamps, scores, status lines, `user_id` | Body prose, button labels |

**The boundary rule:** If the user *reads it as a document*, Newsreader. If the user *operates the instrument*, Inter. If it's an *identifier or timestamp*, JetBrains Mono. When unsure, default to Inter — serif on chrome reads ornamental and hurts scanability. `text-wrap: balance` is applied to all heading elements to prevent widows at narrow breakpoints.

```css
--font-serif:    'Newsreader', Georgia, serif;
--font-sans:     'Geist', system-ui, sans-serif;
--font-mono:     'JetBrains Mono', 'SF Mono', monospace;

/* Type scale */
--text-xs:   12px / 1.5;   /* metadata, timestamps — Geist or JetBrains Mono */
--text-sm:   14px / 1.5;   /* UI chrome — Geist */
--text-base: 17px / 1.65;  /* answer body — Newsreader only */
--text-lg:   20px / 1.45;  /* user questions in thread — Newsreader italic */
--text-xl:   28px / 1.3;   /* page title — Newsreader (hero) or Geist (panel headers) */
--text-2xl:  40px / 1.2;   /* secondary display — Newsreader only */
--text-hero: clamp(96px, 12vw, 144px) / 1.0; /* empty-state wordmark — Newsreader only */

/* Weights */
/* Newsreader: 400 regular, 500 medium, 600 semibold */
/* Inter:      400 regular, 500 medium, 600 semibold */
/* JetBrains:  400 regular, 500 medium */
```

**Font loading (FCP):** Import `@fontsource/*` with `font-display: swap` (default in v5). Subset to weights used (400, 500, 600) — do not load full families. System fallbacks (Georgia, system-ui) render immediately while webfonts load.

**Per-surface assignment (implementation checklist):**

| Surface | Font |
|---|---|
| Empty-state `Aletheia` wordmark | Newsreader **`clamp(96px, 12vw, 144px)`** (`--text-hero`) |
| Empty-state "Ask Aletheia" heading | Newsreader 20px italic |
| Empty-state "She knows." | Newsreader 14px italic, `--accent-truth` |
| Empty-state example chips | Geist 14px |
| Chat input, submit button, `+ New conversation` | Geist |
| User question in thread | Newsreader **20px** italic (`--text-lg`) |
| `response.answer` body | Newsreader 17px regular |
| Citation strip — card title + metadata | Geist 14px / 12px |
| Citation strip — ticket/PR ID line | JetBrains Mono 14px |
| Timeline timestamp + source label | JetBrains Mono 13px |
| Timeline event body text | Newsreader 16px |
| Right sidebar — headers, health rows | Geist |
| Right sidebar — drill-down chunk prose | Newsreader 17px |
| Floating header wordmark | Newsreader 18px |
| Header utilities, theme toggle | Geist |

**Usage rules (must follow):**

- Answer body, user questions, timeline bodies, cited chunk text, "She knows.": **Newsreader**
- All UI chrome (buttons, labels, sidebars, citation card labels, inputs): **Geist**
- All IDs, timestamps, status text: **JetBrains Mono**
- Brand wordmark and empty-state hero only: **Newsreader at display sizes (28px+)**

### 8.3 Spacing scale

```
4 · 8 · 12 · 16 · 24 · 32 · 48 · 64 · 96
```

8px base grid. No arbitrary values.

### 8.4 Radii

Mixed radius system — each surface type has its own rule. This creates visual hierarchy without arbitrary variation.

- **Cards** (citation cards, turn items, health rows): **6px**
- **Inputs** (chat input, search fields): **12px** — slightly rounder, signals interactivity
- **Panels** (right sidebar, left rail overlay): **8px**
- **Pills/chips** (example prompts, entity chips, badges): **999px (full)**
- **Buttons**: primary = **6px**, ghost = **6px**

### 8.5 Shadows

Minimal. The aesthetic is paper, not floating cards.

```css
--shadow-sm: 0 1px 2px rgba(31, 26, 20, 0.04);
--shadow-md: 0 2px 8px rgba(31, 26, 20, 0.06);
/* No --shadow-lg. If you need it, redesign. */
```

### 8.6 Motion

```css
--ease-out:      cubic-bezier(0.16, 1, 0.3, 1);
--ease-spring:   cubic-bezier(0.34, 1.56, 0.64, 1);  /* micro-interactions only: cursor, card hover */
--dur-instant:   80ms;   /* hover bg color */
--dur-quick:     200ms;  /* citations fade, sidebar slide */
--dur-medium:    320ms;  /* page transition */
--dur-reveal:    45ms;   /* sentence/paragraph reveal pacing */

--stagger-wordmark:   300ms;  /* empty-state entrance */
--stagger-heading:   700ms;
--stagger-input:      900ms;
--stagger-sub:        1100ms;
--stagger-chips:      1250ms;
```

**Rules:**

- **Allowed:** opacity fade, border-color, background wash, box-shadow, timeline marker scale(1.17), inset focus shadow on inputs, `--ease-spring` for custom cursor and citation card hover only
- **`transition: all` is banned.** Every transition explicitly lists only the properties it animates.
- **No spring/elastic for content reveal** — sentence/paragraph reveal uses `--ease-out` pacing
- **No scale transforms on hover** for cards (color/border/shadow shift only) — exception: citation card uses `scale(0.98→1.0)` via `--ease-spring` per DESIGN.md §6
- **No parallax, no scroll-jacking, no viewport-triggered section reveals**
- **All motion disabled under `prefers-reduced-motion`** — Living Canvas, cursor trail, skeleton pulse, turn entrance, answer reveal, streaming cursor
- **All hover states gated behind `hoverFine` Tailwind variant** — maps to `@media (hover: hover) and (pointer: fine)`

**Custom cursor motion:**

- `motion` library `useSpring` for cursor position interpolation: `{ stiffness: 100, damping: 10 }`
- 8px bronze dot → 14px ring on `[data-cursor="hover"]`; gold on `[data-cursor="typing"]`
- Trail: 2-3 ghost dots with delayed spring values, `opacity` fade 300ms
- Disabled on touch devices (`pointer: coarse`) and `prefers-reduced-motion: reduce`

**Living Canvas motion:**

- `requestAnimationFrame` with 30fps throttle
- Battery-aware: `navigator.getBattery()` → reduce to 15fps on low battery
- Mouse attraction: spring-based, `stiffness: 50, damping: 5`
- Disabled under `prefers-reduced-motion: reduce` (static nodes)

**Named animations:**

```css
/* StreamingCursor blink — see §5.2 */
@keyframes cursor-blink {
  0%, 100% { opacity: 1; }
  50%      { opacity: 0; }
}
/* Apply: animation: cursor-blink 800ms steps(2, jump-none) infinite; */

@keyframes spinner-pulse {
  0%, 100% { opacity: 0.4; }
  50%      { opacity: 0.8; }
}
/* Apply: animation: spinner-pulse 0.6s ease-in-out infinite; */
```

Both animations are disabled under `prefers-reduced-motion: reduce`:

```css
@media (prefers-reduced-motion: reduce) {
  .streaming-cursor, .spinner { animation: none; }
}
```

### 8.7 Interaction depth

Hover and focus polish with custom cursor. All transitions use `--dur-instant` or `--dur-quick` and `--ease-out` (or `--ease-spring` for micro-interactions). All hover states gated behind `hoverFine` variant (`@media (hover: hover) and (pointer: fine)`).

**Custom cursor:**
- 8px bronze `--brand` dot, `position: fixed`, `z-index: var(--z-tooltip)`, `mix-blend-mode: difference`
- On `[data-cursor="hover"]`: scale to 14px ring, `--ease-spring`
- On `[data-cursor="typing"]`: 10px, gold `--accent-truth`
- Trail: 2-3 ghost dots, 300ms fade
- Disabled on touch (`pointer: coarse`) and `prefers-reduced-motion: reduce`

| Element | Default | Hover | Active / selected |
|---|---|---|---|
| Citation card | taupe border, `--shadow-sm` | bronze border, `--shadow-md`, `--accent-truth-bg` 8% wash, `scale(0.98→1.0)` `--ease-spring`, `cursor: none` | bronze border 2px, `--accent-truth-bg` 12%, sidebar showing detail |
| Timeline row | transparent | `--bg-surface-2` wash, marker `scale(1.17)` GPU | same as hover |
| Example chips | parchment + taupe border | `--brand-soft` wash, text → `--text-primary` | — |
| Button primary | bronze fill | `--brand-hover` | `scale(0.95)` + 1px inset shadow |
| Button secondary | bronze outline | darker border + `--bg-surface-2` wash | `scale(0.95)` + inset shadow |
| Sidebar turn link | text only | `--bg-surface-2` wash | 2px bronze `--brand` left border |
| Chat input | taupe border | — | bronze border + inset shadow + `translateY(-2px)` lift |

**Global cursor rule:** `* { cursor: none !important; }` — custom cursor handles all pointer feedback. Falls back to system cursor under reduced-motion and touch.

### 8.8 Layer stack (z-index)

A semantic z-index scale is used throughout the application. Arbitrary values (e.g. `999`, `9999`) are banned. All z-index values are implemented as **CSS custom properties** on `:root` — components reference `var(--z-*)` rather than literal integers, so the layer order is enforced in one place.

```css
:root {
  --z-content:          0;
  --z-dropdown:       100;
  --z-sticky:         200;
  --z-drawer-backdrop:300;
  --z-drawer:         400;
  --z-toast:          500;
  --z-tooltip:        600;
}
```

### 8.9 The four-color discipline (enforced)

This is non-negotiable. Each accent has exactly one role:

| Color | Where it appears | Where it must NOT appear |
|---|---|---|
| **Deep green** (brand) | Logo, primary buttons, sidebar links, focus rings, citation card icons | Inside answer body text, decorative |
| **Aged brass** (amber) | Citation strip card hover, chunk highlight wash in drill-down | UI chrome, buttons, decorative |
| **Terracotta** | Event-mode timeline rail, timeline markers | Anywhere outside event mode |
| **Dusty rose** | Error states; v1.1 low-confidence borders | Decorative, hover |

Code review checklist: every PR touching color must justify which token it uses and why.

---

## 9. Accessibility

### 9.1 WCAG targets

- **AA minimum** across all text and interactive elements
- **AAA** for answer body (we know users read at length)

### 9.2 Verified contrast ratios (light mode)

| Pair | Ratio | Verdict |
|---|---|---|
| `#1F1A14` on `#F4EFE6` (body) | ~14:1 | AAA ✓ |
| `#1F4A3D` on `#F4EFE6` (brand text) | ~9.5:1 | AAA ✓ |
| `#A67520` on `#F4EFE6` (citation chip text) | ~5.6:1 | AA ✓ |
| `#5C5347` on `#F4EFE6` (secondary text) | ~7.2:1 | AAA ✓ |

Aged brass at `#A67520` passes AA for body text. The original `#C8923A` did not — that's why we darkened it.

### 9.2b Verified contrast ratios (dark mode)

Dark mode tokens (§8.1) against `--bg-page` dark `#161C1A`. Ratios computed via WCAG relative-luminance contrast.

| Pair | Ratio | Verdict |
|---|---|---|
| `#E8E2D6` on `#161C1A` (`--text-primary` body / answer body) | ~13.4:1 | AAA ✓ |
| `#A8A092` on `#161C1A` (`--text-secondary` UI chrome) | ~6.7:1 | AA ✓ (AAA 7:1 not required for chrome) |
| `#7FA896` on `#161C1A` (`--brand` sage — citation IDs, brand text) | ~6.5:1 | AA ✓ (AAA not required for non-body accents) |

Body / answer text passes **AAA (7:1)**. UI chrome and brand accents pass **AA (4.5:1)**. No ratio falls below AA — no fail-fast trigger. If a dark-mode token shifts in future, recompute against `#161C1A` and block merges below 4.5:1.

### 9.3 Keyboard

- A visually hidden skip-to-main-content link appears as the first focusable element on Tab press.
- Icon-only buttons (theme toggle, citation close, sidebar collapse) require `aria-label`. This is mandatory, not optional.
- `/` or `Cmd+K`: focus chat input from anywhere
- `Enter`: submit (when input focused)
- `Shift+Enter`: newline in input
- `Esc`: close citation detail → restore data-sources health panel (v1.1: also cancel streaming)
- `Cmd+\\`: toggle left rail
- `Cmd+.`: toggle right sidebar
- `Tab`: linear focus through citation cards, sidebar items
- Focus rings: `:focus-visible` only — 2px deep green, 2px offset, visible on all interactive elements. Never `:focus` (prevents persistent ring on click).

### 9.4 Screen reader

- **During cosmetic reveal:** answer container uses `aria-live="polite"`. Each newly revealed chunk removes `aria-hidden` from that chunk only — unrevealed chunks stay `aria-hidden="true"` so assistive tech does not read ahead.
- **After reveal completes:** remove `aria-hidden` from all answer chunks; copy/select of full answer must work.
- **`prefers-reduced-motion`:** skip reveal; render full answer at once; single polite `aria-live` update (no per-chunk announcements).
- **Restored turns** (scroll, rail jump, `sessionStorage` hydrate): no reveal, no `aria-live` churn — static complete content.
- Citation strip cards: `aria-label="Source: JIRA-1234, Checkout deploy fails on prod"`
- Connector status dots have text-equivalent in adjacent span (`.sr-only`)
- All icons are `aria-hidden="true"` if accompanied by text; labeled if standalone

### 9.5 Heading hierarchy

The visual hierarchy maps to semantic HTML elements for screen reader navigation. No heading levels are skipped.

- Site wordmark "Aletheia": not a heading — use `<span>` or `<p>`
- User question in thread: `<h2>`
- Answer body: `<p>` elements
- Citation strip / "Sources" label: `<h3>` or `aria-label` on the `<section>` region
- Timeline section heading: `<h3>`
- Right sidebar panel headers (health / citation detail): `<h2>` within the sidebar region

Screen reader users must navigate a logical heading outline. No skipped levels.

### 9.6 Reduced motion

All CSS animations — including skeleton pulse, spinner, StreamingCursor blink, turn entrance fade, and staggered empty-state entrance — are disabled under `prefers-reduced-motion: reduce`. Skeleton renders static at 0.3 opacity. Spinner renders static. Cursor hidden. Entrance animations skip to final state instantly.

---

## 10. Responsive Behavior

| Breakpoint | Layout |
|---|---|
| ≥1400px | Left rail (240) + answer (centered, max 720). Right sidebar **0px in-flow** when collapsed (default); **320px** in-flow when open |
| 1200–1399px | Same as ≥1400px — right sidebar **0px** collapsed (default) or **320px** open; left rail open |
| 900–1199px | Right sidebar **drawer overlay** (0px in-flow when closed); left rail still present |
| 768–899px | Left rail becomes overlay, single-column answer |
| <768px | Single column; **chat input fully functional**; left and right rails accessible via top-bar menu (hamburger / icons) |

Mobile is **degraded, not redesigned**. The primary use case is desktop. We do not promise a great phone experience in v1, but the user can still ask questions and read answers.

**Font loading performance:** Font CDN requires `<link rel="preconnect">` and `<link rel="preload" as="font">` for Newsreader and Inter before first render.

---

## 11. Tech Stack & API Contract

### 11.1 Frontend stack (locked)

- **Framework:** React 18 + Vite + TypeScript (strict)
- **Routing:** React Router 6
- **State:** TanStack Query for server state (`/ask`, `/health`), Zustand for UI state (theme, sidebar mode, demo user JWT, active thread + `conversation_id`)
- **Styling:** Tailwind CSS with custom theme tokens (§8.1) + CSS variables for runtime theme switching + `tailwind-merge` + `clsx` for `cn()` utility
- **Component primitives:** shadcn/ui (Dialog, DropdownMenu, Tooltip, ScrollArea, Popover) — accessible Radix-based, we own all styling. **No full shadcn pull** — cherry-pick components only.
- **Custom cursor:** `motion` library — `useMotionValue`, `useSpring`, `useTransform` per emil-design-eng skill
- **Answer body:** render `response.answer` as plain text — **no** `react-markdown` in v1. Preserve `\n\n` paragraph breaks (`white-space: pre-wrap` or split into `<p>` per paragraph). Avoids XSS/styling complexity. Revisit in v1.1 only if generation starts emitting markdown.
- **Icons:** Lucide React (`Ticket`, `MessageSquare`, `GitBranch`, `Sun`, `Moon`, `ArrowRight`, etc.)
- **Fonts:** self-hosted via `@fontsource/newsreader`, `@fontsource/geist`, `@fontsource/jetbrains-mono` — load with `font-display: swap` to protect FCP (§14)
- **Truncation:** Citation card preview text truncates at 2 lines using `-webkit-line-clamp: 2`. Single-line labels use `text-overflow: ellipsis` with `overflow: hidden`. No other truncation methods.

**v1:** No SSE / `EventSource` dependency. Single `fetch` + JSON parse for `/ask`.

**Custom Tailwind configuration:** `bp900` (900px left-rail breakpoint), `bp1200` (1200px right-sidebar breakpoint), `hoverFine` variant mapping to `@media (hover: hover) and (pointer: fine)`.

### 11.2 Base URL, auth & local dev

- **Base URL:** `VITE_API_URL` (default `http://localhost:8000`) — **no `/api` prefix**
- **Local dev CORS / proxy:** `api/main.py` does not enable CORS today. Use a **Vite dev proxy** in `vite.config.ts`:

  ```ts
  server: {
    proxy: {
      "/ask": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
  ```

  With proxy, set `VITE_API_URL=""` (same-origin) so `fetch("/ask?…")` hits the proxy. For non-proxied setups (e.g. Docker frontend container), add FastAPI `CORSMiddleware` with `allow_origins` including the Vite origin (`http://localhost:5173`).

- **Auth:** `Authorization: Bearer <jwt>` on every `/ask` request. JWT payload: `{ "sub": "<user_id>" }`, HS256, signed with `JWT_SECRET`
- **Demo users** (seeded in Postgres via `storage/postgres_client.py`):
  - `engineering_user`
  - `hr_user`
  - `admin_user`
- **Demo mode flags:**
  - Backend: `DEMO_MODE=true` — shorter context window in retrieval
  - Frontend: `VITE_DEMO_MODE=true` — show user switcher; `VITE_JWT_SECRET` must match backend `JWT_SECRET` for client-side token minting
- **Deep link env (frontend):** `VITE_JIRA_BASE_URL` (demo default: `https://issues.apache.org/jira`), `VITE_GITHUB_REPO` (e.g. `apache/kafka`). Slack omitted in v1.

- **No login UI in v1.**

**Client storage (do not mix):**

| Key / data | Storage | Purpose |
|---|---|---|
| JWT | `localStorage` (`aletheia:jwt`) | Persists across refresh within browser |
| Active thread turns + `conversation_id` | `sessionStorage` (`aletheia:thread`) | Clears on tab close; rail resets on full page refresh |

On first load: read JWT from `localStorage`, or `VITE_DEFAULT_JWT` from env if absent. If missing and not in demo mode, show a blocking setup card: *"Set VITE_DEFAULT_JWT or enable demo mode."* — do not silently default to unsigned requests.

**Non-demo auth env vars:**

| Env var | Purpose |
|---|---|
| `VITE_DEFAULT_JWT` | Pre-minted HS256 token (generate via `scripts/demo.md` Step 3). **Required** when `VITE_DEMO_MODE` is not `true`. |
| `VITE_DEFAULT_USER_ID` | Display fallback only — default `engineering_user`; must match JWT `sub`. |

**Production / release build security:**

- **Never** include `VITE_JWT_SECRET` in production bundles — Vite inlines env vars at build time; omit the secret from prod `.env` entirely.
- **Never** ship the demo user switcher when `VITE_DEMO_MODE !== "true"` at build time (tree-shake or compile-time guard).
- Production auth is server-issued JWT only (`VITE_DEFAULT_JWT` from deploy config or auth service) — no client-side minting.

### 11.3 v1 `/ask` contract

**Citation model (locked):** The LLM returns **prose** with natural source references (`api/prompts/system.md`). The UI renders `answer` verbatim and places **clickable citation cards** from `sources[]` below — not bracket `[n]` superscripts. Chunk numbers in the generation prompt context are for the model only.

#### `GET /`

```ts
interface RootResponse {
  name: string;      // "Aletheia"
  status: string;    // "running"
  version: string;   // "0.1.0"
}
```

#### `GET /health`

Returns `200` when healthy, `503` when unhealthy. Both statuses return valid JSON (`api/health.py` uses `JSONResponse`).

**Client parsing:** Always `res.json()` — do not assume 503 bodies are parseable on older backends. On parse failure, treat as health check error (dusty rose dot, §5.7).

```ts
interface HealthResponse {
  status: "healthy" | "unhealthy";
  checks: {
    qdrant:   { status: "ok" | "error"; message: string };
    redis:    { status: "ok" | "error"; message: string };
    postgres: { status: "ok" | "error"; message: string };
    neo4j:    { status: "ok" | "error"; message: string };
    documents: { status: "ok" | "empty"; message: string };
  };
}
```

#### `POST /ask`

**Request:** query parameters (not JSON body). Auth via `Authorization` header.

```ts
// POST /ask?query=<url-encoded>&conversation_id=<int|null>&top_k=<int>
interface AskParams {
  query: string;              // required
  conversation_id?: number;   // omit on first turn; server creates one
  top_k?: number;             // default 10
}
```

**Response:**

```ts
type QueryRoute = "event" | "factual" | "general";

interface SourceCitation {
  chunk_id: string;
  source: string;                    // "slack" | "jira" | "github"
  source_doc_id: string;
  source_scope: string | null;
  source_scope_name: string;
  score: number;                     // for debug/drill-down; no threshold UI in v1
  text: string;
  chunk_index: number;
  author_email: string | null;
  graph_expanded: boolean;
  created_at: string | null;         // ISO 8601 — added to API response from Qdrant payload
}

interface TimelineEntry {
  chunk_id: string;
  source: string;
  source_scope: string | null;
  created_at: string | null;
  event_id?: string;
  event_title?: string;
  from_timeline?: boolean;           // true only for Neo4j PART_OF reconstructor rows — required for event chrome
  text?: string;                     // present when merged with sources in pipeline
}

interface AskResponse {
  query: string;
  answer: string;                    // prose — render as-is
  sources: SourceCitation[];
  total: number;
  user_id: string;
  conversation_id: number;
  route: QueryRoute;
  entities: string[];                // max 5 — returned today; UI optional (see §11.5)
  timeline: TimelineEntry[];         // from pipeline; may include non-reconstructed fallback rows — UI filters on from_timeline
}
```

**Response fields — shipped in `api/routes/ask.py`:**

| Field | Status |
|---|---|
| `query`, `answer`, `sources`, `total`, `user_id`, `conversation_id`, `route`, `entities`, `timeline` | **Returned** |
| `sources[].created_at` | **Returned** (from Qdrant payload via `context_assembler.py`) |

**Explicitly not in v1 API response:**

| Field | Status |
|---|---|
| `metadata` (status, pr_number, doc_type, …) | Lost at Qdrant upsert — requires payload schema change (approval gate) |
| `external_url` | Built client-side for Jira/GitHub only |
| `follow_ups` | Not implemented |
| `rbac_filtered` / `hidden_count` | RBAC is pre-filter |
| Slack deep links | No workspace URL in payload — omitted |
| SSE stream events | Sync JSON only |

**Other routes (exist but not primary UI):** `POST /ingest/*` — setup/worker path, not consumed by chat UI in v1.

### 11.4 v1 frontend patterns (not workarounds)

| Feature | v1 approach |
|---|---|
| Citations | Prose `answer` + `sources[]` citation strip |
| Multi-turn | Pass `conversation_id` within active thread; omit on new conv / user switch |
| Citation drill-down | `sources[].text` in right panel; replaces health block |
| Demo user switcher | Client JWT; **reset `conversation_id`** every switch |
| Data sources panel | Single health block from `GET /health` |
| Event timeline | `timeline[]` on `/ask`; UI chrome only when `from_timeline === true` on ≥1 row |
| External links | Client utils — Jira + GitHub only |
| Active thread rail | `sessionStorage` / in-memory; resets on refresh |
| Streaming | **Required** cosmetic reveal from full `answer` (§5.2); true SSE in v1.1 (same visual language) |

### 11.5 Mapping PRD UI → v1 data

| UI element | Data source |
|---|---|
| Answer body | `response.answer` — prose, no `[n]` parsing |
| Citation strip | Case C: `sources[]` when `total > 0`. Cases A/B: hidden (§5.2) |
| Citation drill-down | Matching `sources[]` entry by `chunk_id` (Case C only) |
| Ungrounded notice | Case B only: muted line when `total === 0` and no uncertainty anchors |
| Event timeline + chrome | `hasReconstructedTimeline(response)` — `from_timeline === true` on ≥1 row (§5.3) |
| Event-mode label | Same as above — not `route` or `timeline.length` alone |
| Entity chips | **Omit in v1** — not required UI. `entities[]` is returned by `/ask` today (max 5 classifier strings; often empty). Do not build chips unless explicitly scoped; no frontend dependency on this field in v1. |
| Multi-turn context | `conversation_id` param; cleared on user switch |
| Card dates | `sources[].created_at` |
| Jira/GitHub links | Client URL builder — §5.5 |
| User identity | JWT `sub` / `response.user_id` |
| Data sources health | `GET /health` |

### 11.6 v1.1 target API backlog (not implemented)

```
POST   /ask/stream          SSE stream of {type, payload} events
GET    /conversations       [{id, title, created_at, updated_at}]
GET    /conversations/:id   {id, title, messages: [...]}
DELETE /conversations/:id
GET    /sources/status      [{connector_id, name, status, last_synced_at, error?}]
GET    /chunks/:id          {source_type, id, title, full_content, metadata, highlighted_span}
```

**Also v1.1:**

- SSE `/ask/stream` — same reveal pacing, cursor, and citation fade-in as v1 cosmetic reveal (§5.2); only the data source changes
- Per-connector sidebar rows + `/sources/:connectorId` drill-down
- `metadata` fields on Qdrant payload / API (status, pr_number, …) — requires schema approval
- Low-confidence citation UI after RAGAS score calibration
- Slack deep links when `SLACK_WORKSPACE_URL` available
- `last_ingested_at` exposed from Postgres `settings`
- Entity chips — render `entities[]` from `/ask` response (max 5) as clickable chips at the bottom of the turn: below the event timeline when `hasReconstructedTimeline(response)`, otherwise below the citation strip. Click pre-fills the query input (no submit). Requires no backend change — `entities[]` is already returned by `/ask` today (§11.3).

### 11.7 Error handling (v1)

| Condition | UX |
|---|---|
| Network failure | Toast + inline retry on the failed turn |
| 401 Unauthorized | "Session expired" — clear JWT, prompt reload or re-select demo user |
| 503 `/health` | Connector sidebar shows degraded; chat may still work if user proceeds |
| 5xx on `/ask` | Inline error card with manual Retry (no auto-retry — LLM call is expensive) |
| `/ask` timeout (60s) | Abort `fetch` via `AbortController`; inline timeout card with Retry |
| `total === 0` | Cases A/B per §5.2 — never show empty strip |

No mid-stream recovery in v1 (no stream to interrupt).

### 11.8 TypeScript `ask()` client sketch

```ts
const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const ASK_TIMEOUT_MS = 60_000;

export async function ask(
  params: AskParams,
  token: string,
  signal?: AbortSignal,
): Promise<AskResponse> {
  const search = new URLSearchParams({ query: params.query });
  if (params.conversation_id != null) {
    search.set("conversation_id", String(params.conversation_id));
  }
  if (params.top_k != null) {
    search.set("top_k", String(params.top_k));
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), ASK_TIMEOUT_MS);
  const onAbort = () => controller.abort();
  signal?.addEventListener("abort", onAbort);

  try {
    const res = await fetch(`${API_URL}/ask?${search}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      signal: controller.signal,
    });

    if (!res.ok) {
      const detail = await res.text();
      throw new Error(`ask failed: ${res.status} ${detail}`);
    }

    return res.json() as Promise<AskResponse>;
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener("abort", onAbort);
  }
}
```

### 11.9 Resolved / remaining

**Resolved (see locked decisions table in Appendix A):**

- Citation UX → prose + strip
- Timeline → on `/ask`; event chrome gated on `from_timeline`
- `total` as canonical source-count field
- `created_at` on sources; no metadata API field
- Sidebar panel replace behavior
- User switch resets `conversation_id`
- Single health block
- No low-confidence UI in v1
- No `/sources` routes; no `/demo` route
- External URLs client-side; Slack omitted
- Single active conversation rail + multi-turn scroll spec
- Enter submit / Shift+Enter newline
- 720px canonical content width; 6px card radius
- Vite dev proxy + non-demo JWT bootstrap
- Plain text answers (no react-markdown)
- `/health` 503 JSON fix

**Remaining (minor):**

1. **`last_ingested_at`:** show when backend writes/exposes settings key; else health status only
2. **FastAPI CORS:** optional if Vite proxy used; required for split-origin deploys

**Resolved (visual polish — 2026-06-26):**

- Client-side reveal: **required** in v1 (§5.2 chunking spec)
- Empty state: 40px wordmark, 38vh, staggered entrance (§5.1)
- Interaction depth: §8.7
- Right sidebar defaults collapsed ≥1200px (§4.2, §10)

---

## 12. Out of Scope for v1 (explicit list)

- Admin/setup wizard (LangGraph 6-phase) — separate PRD
- Inline answer editing or feedback (thumbs up/down) — Phase 2
- Multi-conversation tabs
- Conversation sharing / export
- Search within conversation history
- Saved queries / pinned answers
- Notifications, real-time updates from connectors
- Mobile-first design
- i18n / localization
- User-configurable color themes beyond light/dark
- Voice input
- File upload to query against
- Bracket `[n]` inline citation chips
- Low-confidence score indicators on citation cards
- Per-connector sidebar rows and `/sources` routes
- Slack "Open in Slack" deep links
- `metadata` fields on API sources (status, pr_number, …)
- Multi-conversation history list / `GET /conversations`

- SSE streaming (v1.1)
- Follow-up suggestion chips (v1.1 — requires grounded generation endpoint)
- Scroll-jacking, parallax, viewport-triggered section reveals on content

---

## 13. Design notes

1. **Citation card title:** first line of `text` (consistent across connectors)
2. **Event block cue:** terracotta border + "Event reconstruction" label when `hasReconstructedTimeline(response)` only
3. **Uncertainty UI cases:** structural `total` + canonical phrase anchors for Case A vs B (§5.2)
4. **Answer reveal:** v1 cosmetic reveal is the delivery aesthetic; v1.1 SSE swaps data source only (§5.2)
5. **Reveal chunking:** paragraph-first (`\n\n`), then `Intl.Segmenter` sentences — never `.split('. ')` (§5.2)
6. **Reveal once:** per-turn reveal on first render only; restored/historical turns show complete content (§5.2)
7. **Right sidebar widths:** collapsed = 0px in-flow; open = 320px (480px drill-down) — not a narrow icon rail (§4.2)
8. **Focus column:** right sidebar collapsed by default ≥1200px keeps answer column Perplexity-like (§10)

## 14. Definition of Done — v1

- [ ] All §5 screens implemented (prose + strip + timeline on event queries)
- [ ] All §7 states designed and built
- [ ] Light and dark themes both fully functional
- [ ] WCAG AA verified on all text, AAA on answer body (axe-core in CI)
- [ ] Keyboard shortcuts from §9.3 all working
- [ ] `prefers-reduced-motion` respected everywhere
- [ ] Responsive down to 768px without horizontal scroll
- [ ] **Sync `POST /ask` working end-to-end** with backend (query params + JWT)
- [ ] All four colors used only in their assigned roles (manual review)
- [ ] Event timeline + chrome only when `hasReconstructedTimeline(response)` (`from_timeline === true`)
- [ ] Uncertainty Cases A/B/C implemented per §5.2 (including ungrounded notice)
- [ ] Citation strip + drill-down; no bracket inline chips
- [ ] User switcher resets `conversation_id` per switch; three-user RBAC demo works
- [ ] No console errors, no React strict-mode warnings
- [ ] Lighthouse accessibility ≥ 95
- [ ] First contentful paint < 1.5s on a 4G connection (`font-display: swap`, subsetted `@fontsource` weights)
- [ ] `/chat?q=...` deep link pre-fills input without auto-submit
- [ ] Non-demo auth: `VITE_DEFAULT_JWT` required; no `VITE_JWT_SECRET` in production builds
- [ ] README updated with frontend setup instructions
- [ ] Sentence/paragraph cosmetic reveal + `StreamingCursor` on every successful `/ask` (§5.2)
- [ ] Empty state staggered entrance (§5.1)
- [ ] Right sidebar defaults collapsed at viewport ≥1200px (§4.2, §10)
- [ ] Interaction depth per §8.7 on citations, timeline rows, chips, buttons, sidebar links
- [ ] Reveal runs once per turn; scroll/rail restore does not re-animate (§5.2)
- [ ] Unrevealed answer chunks use `aria-hidden` until visible (§9.4)
- [ ] Right sidebar collapsed = 0px in-flow; open = 320px / 480px drill-down (§4.2)
- [ ] Living Canvas renders at 30fps, battery-aware, disabled under reduced-motion
- [ ] Custom cursor with spring physics, bronze dot, gold on input, ghost trail; disabled on touch + reduced-motion
- [ ] Connection Graph panel in event mode with 12-20 SVG nodes, hover highlighting, static under reduced-motion
- [ ] Three connector health rows with shared `/health` signal; bronze/parchment palette throughout
- [ ] Geist font loaded with `font-display: swap`; no Inter anywhere in UI chrome
- [ ] `hoverFine` Tailwind variant gates all hover states; `* { cursor: none }` with system fallback under reduced-motion
- [ ] All `--ease-spring` used ONLY for cursor and card micro-interactions (not content reveal)
- [ ] Input 12px radius, bronze arrow submit button, `translateY(-2px)` lift on focus
- [ ] Empty state: `clamp(96px,12vw,144px)` wordmark, staggered entrance per §5.1, "She knows." in gold italic
- [ ] Floating header appears on scroll with hairline border; no permanent top bar
- [ ] LeftRail overlay-only (shadcn Dialog sheet), text-only turns with timestamps
- [ ] Mixed radius system applied: cards 6px, input 12px, panels 8px, pills 999px

**Stretch / v1.1:** SSE streaming; low-confidence UI; conversation list API; per-connector status via `/sources/status`.

---

## Appendix A: Locked Decisions

These are the design calls we made and the reason we made them. Each row records a choice we committed to — what we built, what we deferred, and why the alternative would have cost us clarity, security, or alignment with the backend contract. Do not reopen these in implementation without an explicit PRD revision.

### Locked implementation decisions (2026-06-26; updated 2026-06-29)

| # | Decision |
|---|---|
| 1 | **Citation UX:** Prose answer as-is + citation strip from `sources[]`. **No** bracket `[n]` inline chips — do not change `api/prompts/system.md`. |
| 2 | **`timeline` on `/ask`:** Return on sync JSON response; no separate timeline endpoint. |
| 3 | **`sources[]` enrichment:** Add `created_at` only. No `metadata` fields (lost at Qdrant upsert; schema change deferred). No `external_url` API field — build client-side (Jira/GitHub only). |
| 4 | **Right sidebar:** Single panel — connector health by default; citation detail **replaces** it on click; Esc/close restores health. No tabs or **stacked in-panel overlay** (health + citation visible at once). Responsive **drawer overlay** at narrow breakpoints (§4.2, §10) is allowed. |
| 5 | **User switcher:** Always omit `conversation_id` after switch — new server thread per user. |
| 6 | **Connector sidebar (REVERSED 2026-06-29):** Three connector rows (Slack, Jira, GitHub) with shared `/health` aggregate signal. Per-connector real status in v1.1 via `GET /sources/status`. Honest about shared signal; visually richer. |
| 7 | **Low-confidence UI:** Omit entirely in v1 (threshold uncalibrated). Add in v1.1 after RAGAS baseline. |
| 8 | **`/sources/:connectorId`:** No route, no placeholder pages in v1. |
| 9 | **External URLs:** Client-side only. Demo: hardcoded Apache Jira + `VITE_GITHUB_REPO`. Production: `JIRA_BASE_URL`, `GITHUB_REPO`, `SLACK_WORKSPACE_URL` env vars. **Slack deep links skipped in v1.** |
| 10 | **Left rail:** Client-local **single active conversation**; overlay-only at all breakpoints (shadcn Dialog sheet); server `conversation_id` for multi-turn within session; rail resets on refresh. `GET /conversations` is v1.1. |
| 11 | **Event chrome:** Terracotta timeline UI only when `timeline.some(e => e.from_timeline === true)` — not merely `timeline.length > 0` (pipeline may fall back to `sources[:5]` without real event graph). |
| 12 | **Answer rendering:** Plain text only in v1 — no `react-markdown`. System prompt produces prose, not markdown. |
| 13 | **Submit shortcut:** `Enter` submits, `Shift+Enter` newline — not `Cmd+Enter`. |
| 14 | **Source count field:** Use `total` everywhere; it always equals `sources.length` on `/ask` responses. |
| 15 | **Visual polish (v1, updated):** Required cosmetic answer reveal (`Intl.Segmenter` chunking, §5.2); Living Canvas ambient background; custom cursor (bronze dot, spring physics, ghost trail); Connection Graph panel below event timeline; bronze/parchment palette; Geist font; empty-state `clamp(96px,12vw,144px)` wordmark; `hoverFine` Tailwind variant gates all hover states. |
| 16 | **Living Canvas:** Canvas 2D knowledge-graph background, 60-80 nodes, spring mouse attraction, 30fps rAF throttle, battery-aware. Visual metaphor for the product. Disabled under `prefers-reduced-motion`. |
| 17 | **Custom cursor:** Bronze dot with `motion` library spring physics (`useMotionValue`, `useSpring`), `stiffness: 100, damping: 10`. Gold on input (`data-cursor="typing"`). 2-3 ghost trail dots. `hoverFine` gated. Disabled on touch + reduced-motion. `mix-blend-mode: difference`. |
| 18 | **Connection Graph:** SVG panel below event timeline, 12-20 nodes, force-directed layout. Node shapes per source: circle (Slack), square (Jira), diamond (GitHub). Bronze = cited, grey = supporting. Hover highlights node + edges + citation card. Static under reduced-motion. |
| 19 | **Font:** Geist replaces Inter for UI chrome. Newsreader + JetBrains Mono unchanged. `@fontsource/geist` with `font-display: swap`. |

**Why we chose each:**

1. We chose prose + citation strip over inline `[n]` chips because the system prompt already produces natural citations and changing it would break backend alignment.
2. We chose `timeline` on the sync `/ask` response over a separate endpoint because v1 ships one request per query and a second round-trip adds latency without benefit.
3. We chose `created_at` only on `sources[]` over `metadata` / `external_url` API fields because metadata is lost at Qdrant upsert and schema changes require an approval gate.
4. We chose single-panel replace (health ↔ citation) over tabs or stacked overlays because two simultaneous sidebar modes split attention during verification.
5. We chose clearing `conversation_id` on user switch over persisting the thread because RBAC demo users must never inherit another user's server-side context.
6. We chose three connector rows with shared signal over one block because visual differentiation (three rows, three icons) is richer and the honest caveat (shared signal today, real per-connector in v1.1) is documented in the spec — evaluators see three connectors as distinct entities in the system, not one fused blob.
7. We chose omitting low-confidence UI in v1 over score-threshold borders because RAGAS calibration does not exist yet and false warnings would erode citation trust.
8. We chose no `/sources/:connectorId` routes over placeholder pages because v1 has no per-connector status API and dead routes read as unfinished product.
9. We chose client-built external URLs over API `external_url` fields because Slack workspace URLs are not in the payload and Jira/GitHub patterns are deterministic from chunk text.
10. We chose a client-local single active thread over a conversation list because `GET /conversations` is v1.1 and incident use needs turn jump, not inbox management.
11. We chose terracotta chrome gated on `from_timeline === true` over `timeline.length > 0` because the pipeline falls back to `sources[:5]` without a real event graph.
12. We chose plain-text answer rendering over `react-markdown` because the system prompt emits prose, not markdown, and parsing would add XSS and styling risk for no v1 gain.
13. We chose `Enter` to submit over `Cmd+Enter` because single-key submit matches the instrument posture and is faster under incident pressure.
14. We chose `total` as the canonical source-count field over mixing `sources.length` in conditionals because the API guarantees they are equal and one field prevents drift bugs.
15. We chose Living Canvas + custom cursor + Connection Graph because DESIGN.md §8-11 makes the case that an "instrument" aesthetic needs visual metaphor — the canvas is the "this isn't just a chatbot" moment that justifies the product; the cursor makes the interface feel precise rather than generic; the graph shows the cross-source linking that differentiates Aletheia from RAG-with-citations.
16. We chose bronze/parchment over forest green because DESIGN.md §4 reasoning is product-specific ("old instruments, scientific equipment, patina") — not generic AI aesthetic. Two skills flagged cream/bronze as an AI-default tell but the reasoning was not product-grounded; the user confirmed bronze+parchment fits Aletheia's identity.
17. We chose Geist over Inter because two independent skills (minimalist-ui, high-end-visual-design) explicitly ban Inter as overused in AI products. The user confirmed the override.
18. We chose spring easing (`--ease-spring`) for cursor/card micro-interactions only because emil-design-eng skill showed that spring physics on continuous mouse values eliminates cursor lag; content reveal stays ease-out-quart because CSS animations outperform JS under load.
19. We chose the mixed radius system (6/8/12/999px) because DESIGN.md §9 establishes that different surface types deserve distinct radii — this creates visual hierarchy without arbitrary variation.

---

## Appendix B: Sample Answer Rendering

See **What the product looks like** — example (a) *Factual answer with citations* — for the canonical rendering reference. Prose answer + receipt strip is the v1 heartbeat of the product.
