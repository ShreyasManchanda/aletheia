# North Star — pre-merge visual checklist

Run before merging any PR that touches `frontend/src` UI. From PRD **Design North Star** (§).

## The test

1. Could this be mistaken for a different AI product? → redesign
2. Does it look like a Figma SaaS template? → redesign
3. Would it feel at home in a design magazine? → keep going
4. Does typography do most of the visual work? → correct direction
5. Is there a gradient anywhere? → remove it

## Slop ban (block merge if present)

- [ ] No gradient orbs, glowing blobs, or decorative gradients
- [ ] No glassmorphism / `backdrop-blur` on cards
- [ ] No dark + neon accent uniform look (dark mode = creative.inc void, sage brand)
- [ ] No AI brain / neural network / sparkle / "Powered by AI" decoration
- [ ] No centered hero with floating chat input over gradient
- [ ] No 3+ identical feature card grids
- [ ] No spring/elastic/parallax/scroll-triggered reveals
- [ ] No magnetic buttons, custom cursors, hover trails
- [ ] No animation longer than 400ms (except 800ms cursor blink per §8.6)

## Typography

- [ ] User reads it → Newsreader
- [ ] User operates it → Inter
- [ ] IDs / timestamps → JetBrains Mono
- [ ] No serif on buttons, labels, or nav chrome

## Four colors (one role each)

- [ ] `#1F4A3D` — brand, buttons, focus, icons only
- [ ] `#A67520` — citation hover / highlight wash only
- [ ] `#B5533C` — event timeline rail/markers only
- [ ] `#C77B7B` — error states only

## Layout

- [ ] Reading column max 720px, centered
- [ ] 60%+ content area vs chrome at desktop
- [ ] Left rail 240px nav only; right sidebar citation drill-down only
