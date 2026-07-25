DESIGN.md — Aletheia Frontend Design Vision

Version: 1.1 Status: Active — Updated with empty state redesign
1. What This Document Is

This is not a CSS spec. The PRD handles that. This is the design soul — the document you paste to any AI, designer, or contributor before they touch a pixel. It answers: what does Aletheia feel like?

If the PRD is the skeleton, this is the nervous system.
2. The Name

Aletheia. That's it. That's the hero.

No Greek wordmark. No subtitle on first load. No badges. No "Powered by..." The word Aletheia set in a large editorial serif, centered on screen, floating over a living atmospheric canvas. The name carries 2,500 years of meaning — truth, unconcealedness, the act of revealing what was hidden. It doesn't need a subtitle. It doesn't need explanation. It needs to be seen.

The name IS the brand. If someone screenshots the empty state, the only thing on screen is "Aletheia" and the canvas behind it. That's the whole pitch.
3. The One Feeling

Open Aletheia. The name appears over a slow, breathing canvas of connected nodes and dissolving edges — like watching ink spread through water in reverse. You don't understand what it means yet. But it feels important.

By minute ten, the canvas is invisible. You only remember the answers.
4. Color — Stone, Ink, and Light

The current palette (forest green, parchment, terracotta) reads like a luxury hotel lobby. Green doesn't connect to truth or Greekness. It connects to Gucci. We're redoing it.
Light Mode — "Ink on Parchment"

--bg-page:        #F5F0E8;   /* aged paper — history in the surface */
--bg-surface:     #FDFBF7;   /* fresh paper, lifted */
--bg-surface-2:   #EDE8DC;   /* pressed paper on hover */

--text-primary:   #1A1612;   /* ink — near-black with warm brown */
--text-secondary: #6B6259;   /* faded ink */
--text-tertiary:  #9B9285;   /* ghost ink — metadata */

--border:         #D6CEC0;   /* aged paper edge */
--border-strong:  #B8AE9D;   /* visible edge */

--brand:          #8B5E3C;   /* warm bronze — truth revealed, aged metal */
--brand-hover:    #6D4A2F;   /* deeper bronze */
--brand-soft:     #D4B896;   /* bronze wash */

--accent-truth:   #C49A6C;   /* warm gold — illumination */
--accent-truth-bg: #F5E6D0;  /* gold wash */

--accent-terra:   #B5533C;   /* event timeline only */

Dark Mode — "Truth in the Dark"

--bg-page:        #0F0D0A;   /* deep ink — warm black */
--bg-surface:     #1A1612;   /* lifted surface */
--bg-surface-2:   #252018;   /* hover */

--text-primary:   #F0E8D8;   /* warm white */
--text-secondary: #A09888;   /* warm grey */
--text-tertiary:  #6B6259;   /* dim */

--border:         #2E2820;   /* subtle */
--border-strong:  #4A4236;   /* visible */

--brand:          #C49A6C;   /* warm gold — lifted for dark */
--brand-hover:    #D4B896;   /* lighter gold */

--accent-truth:   #D4B896;   /* bright gold */
--accent-truth-bg: rgba(212, 184, 150, 0.12);

--accent-terra:   #D4896E;   /* warmed terracotta */

The color philosophy

Bronze/gold is the truth color. Not bright yellow. Warm bronze — old instruments, scientific equipment, patina on a well-used tool. When Aletheia reveals an answer, gold accents signal this was hidden, now you can see it.

Parchment, not white. Paper that's been handled. Not sterile. Stories in the grain.

Ink, not black. #1A1612 has warm brown undertones. The color of actual ink on paper.
Color	Role
Warm bronze	Logo, primary buttons, focus rings
Warm gold	Answer reveals, citation highlights, hover washes
Terracotta	Event timeline only
Dusty rose	Errors only
5. Typography — The Editorial Engine

70% of this design is typography. If the fonts are wrong, nothing else matters.
The family
Family	Role	Vibe
Instrument Serif (or Newsreader)	Document voice — reading, headlines, the wordmark	A well-set book. Confident, warm, timeless.
Inter	UI chrome — buttons, labels, navigation	Precision. Invisible when working.
JetBrains Mono	Machine text — IDs, timestamps, scores	Functional honesty.
The scale

Display:     96-144px  — the name "Aletheia" on the empty state
Headline:    36-48px   — answer headers, event titles
Title:       28-32px   — panel titles, sidebar
Body:        17px      — answer text
Small:       14px      — UI chrome, citation metadata
Caption:     12px      — timestamps, IDs

The asymmetry rule

Aletheia uses severe typographic asymmetry. Not everything centered. Not everything the same size. Editorial — like a magazine spread, not a CMS template.

    The name on the empty state: massive, centered, 96-144px. This is the exception to the asymmetry rule — it IS centered, because it's the singular statement.
    Answer text: 720px column, citation strip offset — not flush
    Sidebar headers: different baseline than main content
    Timestamps: right-aligned against the terracotta rail

Serif does 80% of the visual work. Sans-serif handles the 20% that needs to be functional.
6. Spatial Design — Depth Without Glassmorphism
The layer stack

Layer 0:  The Living Canvas (animated background)
Layer 1:  The Reading Surface (answers, citations)
Layer 2:  Sidebars and Panels
Layer 3:  The Input Bar (floating, elevated)
Layer 4:  Modals and Overlays
Layer 5:  Toasts and Tooltips

Depth mechanics

Depth through:

    Shadow graduation — deeper = more shadow
    Surface brightness — each layer slightly lighter (light mode) or brighter (dark mode)
    Edge treatment — panels above Layer 1 get 1px --border-strong
    Subtle scale — citation cards 0.98 → 1.0 on hover. Timeline markers 1.0 → 1.17

No backdrop-filter: blur(). No gradient overlays. The aesthetic is stacked paper, not floating glass.
7. Motion — Tactile, Kinetic, Alive
The easing

--ease-out: cubic-bezier(0.16, 1, 0.3, 1);
--ease-in-out: cubic-bezier(0.65, 0, 0.35, 1);
--ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1); /* micro-interactions only */

The vocabulary

Content reveal: Sentences appear one at a time with weight — ink drawn onto paper. Cursor ▍ blinks with steps(2). 45ms between chunks. 10s flush.

Page transitions: opacity: 0→1 + translateY(8px→0) over --dur-quick (200ms). Elements arrive under their own weight.

Hover states: Border darkens, shadow deepens, gold wash at 8% opacity. The card lifts by shadow growing, not by moving up.

What motion NEVER does: No bounces. No cycles. No parallax. No scroll-triggered reveals. Max 400ms per transition. All motion respects prefers-reduced-motion.
8. The Living Canvas — Background as Experience

The background is alive. Not static. Not a gradient. A knowledge graph visualization — the visual metaphor for what Aletheia does.
What it looks like

    Nodes: Small circles (2-6px) in --brand-soft and --border, slowly drifting
    Edges: Thin lines (0.5-1px) at 20-40% opacity, fading as nodes drift apart
    Clustering: Nodes form loose clusters — information grouping around topics
    Motion: 1-2px/second drift. Near-invisible. Like watching clouds
    Mouse interaction: Nodes within 200px gently attract or repel. Subtle gravitational awareness
    Density: 60-80% empty space. This is NOT a star field. A quiet, breathing network

Technical

    Canvas 2D (not WebGL for v1)
    60-80 nodes max, 40-60 edges
    30fps on battery
    position: fixed; z-index: 0
    Main content surface has --bg-page with slight opacity so canvas breathes through
    Disabled under prefers-reduced-motion

9. The Chat Input — A Floating Instrument
Design

    Floating card centered in reading column, max-width 720px
    Surface: --bg-surface + --shadow-md
    Border: 1px --border, transitions to --brand on focus
    Height: 56px
    Font: Inter 16px
    Radius: 12px (softer than 6px cards — this is the living interface)
    Placeholder: "Ask Aletheia..." in --text-tertiary
    Submit: Enter. Bronze arrow on right, scale(0.95) on press

Focus state

Border shifts to bronze (200ms). 1px inset shadow appears. Living Canvas nodes near the input drift slightly outward — breathing room.
The floating feel

translateY(-2px) lift relative to the surface. Shadow reinforces the hover. The only element that floats this deliberately. Everything else is stacked paper. The input is the pen hovering above the page.
10. The Empty State — First Impression in 3 Seconds

This is the most important screen. This is where someone decides Aletheia is special.
Layout

┌──────────────────────────────────────────────────────┐
│                                                      │
│                                                      │
│                                                      │
│                                                      │
│                  A l e t h e i a                     │
│                                                      │  ← 96-144px serif, centered
│                                                      │     the ONLY thing on screen
│                                                      │     over the breathing canvas
│                                                      │
│                                                      │
│                                                      │
│              ┌──────────────────────────┐            │
│              │ Ask Aletheia             │            │  ← heading, 20px serif italic
│              │                          │            │
│              │ ┌──────────────────────┐ │            │
│              │ │ Ask Aletheia...   ↵  │ │            │  ← the floating input
│              │ └──────────────────────┘ │            │
│              └──────────────────────────┘            │
│                                                      │
│           ┌─────────────────────────────────┐        │
│           │ She knows.                      │        │  ← 14px serif, warm bronze
│           └─────────────────────────────────┘        │     quiet confidence
│                                                      │
│         "Who approved the Kafka migration?"          │  ← example chips
│              "Show me #incidents last week"           │     staggered, asymmetric
│       "What's blocking JIRA-1234?"                    │     real engineer language
│                                                      │
│                                                      │
│       ● ○ ●      ← Living Canvas breathes           │
│     ○    ●   ○      (visible through the            │
│        ○  ●          parchment surface)              │
│                                                      │
└──────────────────────────────────────────────────────┘

The hierarchy

    Aletheia — massive, serif, centered. The name is the hero. Nothing competes with it. The canvas breathes behind it.
    "Ask Aletheia" — small heading above the input, serif italic, warm. A gentle prompt, not a command.
    The input — the floating instrument. The user's voice.
    "She knows." — bronze text, serif, 14px. Quiet confidence. Not a tagline. An assurance.
    Example chips — staggered, asymmetric placement. Real engineer language. They look like someone scattered them on a desk, not lined them up in a grid.

The entrance sequence

    0ms: Canvas fades in, nodes already drifting
    300ms: The name "Aletheia" arrives — opacity: 0→1 + translateY(16px→0) with weighted ease (400ms duration). This is the big moment. The name lands with gravity.
    700ms: "Ask Aletheia" heading fades in
    900ms: Input bar — opacity: 0→1 + translateY(8px→0)
    1100ms: "She knows." fades in (bronze, warm)
    1250ms: First example chip
    1350ms: Second chip (offset left)
    1450ms: Third chip (offset right)

Total reveal: 1.45 seconds. Not fast. Deliberate. Like a well-designed piece of print being revealed page by page.

Under prefers-reduced-motion: Everything appears instantly.
11. Connection Visualization — Knowledge Graph Panel

Below answers in event mode, a compact graph shows source relationships.
Design

    12-20 nodes specific to this answer
    Nodes: Circles (Slack), squares (Jira), diamonds (GitHub)
    Colors: Bronze = primary (cited). Warm grey = supporting (connected)
    Edges: Shared participants, temporal proximity, cross-references
    Interaction: Hover highlights node + connected edges + citation card above
    Size: Max 400px wide, within the 720px answer column

This is the "oh, this isn't just a chatbot" moment. Aletheia mapped the relationships. The hidden connections, made visible.
12. Component Philosophy
Source

shadcn/ui for accessible primitives (Dialog, Tooltip, DropdownMenu, ScrollArea, Tabs, Popover). We own every pixel of visual design. Primitives handle accessibility and keyboard nav.
The aesthetic

Cards: Stacked paper. 6px radius. 1px border. Shadow on hover only. Surface --bg-surface, hover lifts to --bg-surface-2 or adds gold wash.

Buttons: Primary (bronze fill), secondary (bronze outline), ghost (no border). scale(0.97) on :active with inset shadow. 6px radius. Inter 14px semibold.

Chips/Tags: Parchment surface, taupe border, radius 999px. Gold wash on hover.

Toasts: Bottom-right, parchment, bronze left border (4px), 4s auto-dismiss. --shadow-md.

Skeletons: Warm taupe lines on parchment, pulsing 0.3→0.6 opacity over 0.8s.

13. Anti-Slop Rules (Updated)

BANNED:
- Gradient orbs / glowing blobs
- Backdrop-filter: blur() — except see Glass materials exception below
- Particle effects (except Living Canvas)
- Neon accents on dark backgrounds
- AI-brain imagery / sparkle icons
- Elastic/spring easing on content
- Parallax / scroll-triggered reveals
- Carousel sliders
- Magnetic buttons / hover trails
- "Transform your workflow" copy
- 3-card grids for every section
- Inter-only dark-mode-with-one-accent-color

## Glass materials — scoped exception

The general ban on glassmorphism (frosted cards floating on a gradient,
generic SaaS decoration) still applies. The exception: `panel-glass`,
`chat-glass`, and `chat-bubble` use `backdrop-filter: blur()` specifically
to let the Living Canvas graph and Fog Layer remain visible through the
sidebar and chat surfaces. This is a deliberate material choice tied to
the product's void/atmosphere concept, not decorative glass. Panels are
letting the environment show through, not floating a frosted card for its
own sake. This exception is limited to these three classes; no other
component should adopt `backdrop-filter` without updating this section.

REQUIRED:
- Typography does the visual work
- 60%+ empty space on every screen
- Every animation has physical weight
- Copy sounds like a human colleague
- Living Canvas is the only decorative background
- Every interactive element has a tactile hover/active state
- A custom cursor that reinforces the product identity

13A. Custom Cursor — The Point of Contact

We reversed the cursor ban. You want personality at the pixel level. A custom cursor is the single most visible micro-detail in any web product. It's the first thing someone notices after the layout, and it's the thing they feel 100% of the time they're using the product.
The design

Default state: A small solid circle — 8px diameter, --brand (warm bronze) fill. Clean, precise, warm. Not a crosshair. Not an arrow. A dot. Like the tip of a well-made pen hovering above paper.

On interactive elements (buttons, links, citation cards, timeline rows): The dot scales up to 14px and gains a 2px ring in --brand at 40% opacity. The ring expands outward like a ripple — not a spring, a weighted ease. The cursor says "I can do something here."

On the input bar: The dot shifts to --accent-truth (warm gold) and grows to 10px. The input is where the user speaks — the cursor reflects that shift in mode. You're not browsing anymore, you're writing.

On draggable elements (future — timeline scrubber, graph nodes): The dot becomes a 20px circle with a subtle inner shadow, like a thumb pressing into clay. It feels tactile.
The technical approach

/* Default cursor */
.custom-cursor {
  width: 8px;
  height: 8px;
  background: var(--brand);
  border-radius: 50%;
  position: fixed;
  pointer-events: none;
  z-index: 9999;
  transition: width 200ms var(--ease-out),
              height 200ms var(--ease-out),
              background 200ms var(--ease-out),
              box-shadow 200ms var(--ease-out);
  transform: translate(-50%, -50%);
  mix-blend-mode: difference; /* optional — inverts over light/dark surfaces */
}

/* Hover on interactive */
.custom-cursor.hovering {
  width: 14px;
  height: 14px;
  box-shadow: 0 0 0 2px rgba(139, 94, 60, 0.4);
}

/* Hover on input */
.custom-cursor.typing {
  width: 10px;
  height: 10px;
  background: var(--accent-truth);
}

/* Hide default cursor everywhere */
* { cursor: none !important; }

The behavior

    Cursor follows mouse with 1-frame delay (not instant, not lagging — just enough to feel physical)
    On prefers-reduced-motion: reduce → default OS cursor, no custom cursor
    On touch devices → no cursor at all (obviously)
    The cursor leaves a faint trail of 2-3 ghost dots that fade out over 300ms — like ink dots from a pen lifted off paper. Very subtle. Only visible when moving quickly. Disabled under reduced-motion.

Why this matters

The custom cursor is the thing that makes Aletheia feel crafted at a level most products don't reach. When someone moves their mouse across the canvas and the bronze dot follows with physical weight, when it expands over a citation card, when it shifts to gold over the input — they feel like they're operating an instrument, not using a website. It's the macOS dock magnification principle applied to the cursor: small detail, huge feel.


14. Product Voice

Aletheia talks like a well-read engineer. Not a chatbot. Not a help desk.
Tone

    Direct: "Here's what I found." not "I've searched through your knowledge base..."
    Honest: "I couldn't find a clear record of that." not "I'm sorry, but..."
    Specific: "Maya noted in #platform-eng on March 22..." not "Someone mentioned..."
    Never apologetic. Found it or didn't.
    Never salesy. No "Great question!" No "Let me help you with that!"

Example prompts (the chips)

"Who approved the Kafka migration?"
"Show me everything from #incidents last week"
"Why did we switch off Datadog?"
"What's blocking JIRA-1234?"

Real engineer language. Not product demo scripts.
15. Motion Timing

--dur-instant:   80ms;    /* hover bg, border color */
--dur-quick:     200ms;   /* fade-ins, sidebar slide */
--dur-medium:    320ms;   /* page transitions, panel open */
--dur-reveal:    45ms;    /* between sentence chunks */
--dur-cursor:    800ms;   /* cursor blink */

/* Empty state stagger */
--stagger-name:     0ms;
--stagger-heading:  400ms;
--stagger-input:    600ms;
--stagger-sheknows: 800ms;
--stagger-chips:    950ms + (i * 100ms);

16. The Benchmark

    "If I screenshot this and show someone who builds websites, will they say 'who made this?'"

If it looks like a template — redesign. The benchmark isn't "does it look good." It's "does it have a point of view."

Aletheia's point of view: the name, the canvas, the truth. That's the whole product.
17. Component Library Sources
Source	Use for
shadcn/ui	Accessible primitives
reactbits.dev	Motion patterns, animated components
21st.dev	Premium component patterns
Mobbin	Layout references, real product screens
Godly	Awwwards-level inspiration
Supaero	Component showcases