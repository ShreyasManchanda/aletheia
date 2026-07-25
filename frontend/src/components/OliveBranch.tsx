import { useEffect, useRef } from "react";
import * as THREE from "three";
import { prefersReducedMotion, isTouchDevice } from "../lib/gsap";

// ── Branch — node-and-edge graph: stem nodes + edges, directional leaf
//    sprays (twin-bezier-margin leaves fanning narrowly from each stem
//    node), rigid-body motion per leaf. ────────────────────────────────
//
// Stem is built from nodes + curved inter-node edges (no separate
// continuous stroke) — dense enough to read as one smooth sweep. Stem
// nodes are the largest (5.5px), leaf margin/midrib nodes medium (3px),
// leaf tips smallest (1.5px) — a uniform size hierarchy by role, not a
// continuous taper.
//
// Sprays are directional, not radial: a narrow ~100° cone biased toward
// the outside of the stem's curve, so each reads as a bouquet reaching
// outward from the branch. No mechanical stem→leaf connector — a leaf's
// base node IS the stem node coordinate; the midrib and margins begin
// exactly there. Spray positions along the stem are irregular (seeded
// jitter from even spacing).
//
// Each leaf is built once with a fixed outline, then moved as a single
// rigid body (translate + rotate) every frame; leaves sharing a spray
// origin each get their own independent transform. Sub-perceptual tremor
// (±0.5px) stays per-node.
//
// Carried forward: seeded RNG, prefers-reduced-motion + tab-visibility
// pause, runtime DOM collision check (60px margin) covering wordmark +
// tagline + input + chips, entrance + answer-mode transitions, light
// leak, theme toggle. The branch path stays LOW across the full
// horizontal span of the text zone — it never cuts up through the
// middle (that was the tested legibility failure mode). Cross-spray
// bridges reconnect leaf nodes.

// ── Stem control points (viewport-relative, 0-1, y down) ────────────────
const P0 = { x: -0.18, y: 1.12 };
const P1 = { x: 0.28, y: 0.925 };
const P2 = { x: 0.83, y: 0.875 };
const P3 = { x: 1.15, y: -0.12 };
const STEM_A = { P0, P1, P2, P3 };
const STEM_NODE_COUNT = 18;
const STEM_FADE_START = 0.06;
const STEM_FADE_END = 0.94;
function edgeFadeOpacity(t: number): number {
  if (t < STEM_FADE_START) return t / STEM_FADE_START;
  if (t > STEM_FADE_END) return (1 - t) / (1 - STEM_FADE_END);
  return 1;
}
const STEM_WIDTH_BASE = 5.0;
const STEM_WIDTH_TIP = 0.8;
const STEM_CLUSTER_BULGE = 1.5;
const STEM_CLUSTER_SIGMA = 0.02;
const STEM_FILL_OPACITY = 0.38;

// ── Spray attachments — golden-ratio distribution for irregular gaps
//    across the stem. Sorted ascending so adjacency in the array means
//    "next spray along the branch" (bridges link consecutive entries).
const SPRAY_COUNT = 4;
function generateSprayAttachments(): { t: number; seed: number }[] {
  const rng = mulberry32(20260705);
  const out: { t: number; seed: number }[] = [];
  const PHI = (Math.sqrt(5) - 1) / 2; // ~0.618
  for (let i = 1; i <= SPRAY_COUNT; i++) {
    const t = 0.12 + ((i * PHI) % 1) * 0.76;
    const jitter = (rng() - 0.5) * 0.04;
    out.push({ t: THREE.MathUtils.clamp(t + jitter, 0.12, 0.88), seed: 11 + i * 17 });
  }
  out.sort((a, b) => a.t - b.t);
  return out;
}
const SPRAY_ATTACHMENTS = generateSprayAttachments();
function stemWidthAt(t: number): number {
  const base = THREE.MathUtils.lerp(STEM_WIDTH_BASE, STEM_WIDTH_TIP, t);
  let bulge = 0;
  for (const att of SPRAY_ATTACHMENTS) {
    const d = Math.abs(t - att.t);
    if (d < 0.08) bulge += STEM_CLUSTER_BULGE * Math.exp(-(d * d) / (STEM_CLUSTER_SIGMA * STEM_CLUSTER_SIGMA));
  }
  return base + bulge;
}

// Per-leaf length range (verified on-screen CSS pixels — the ortho camera
// maps 1 world unit = 1 screen px, so these render at face value).
const LEAF_LENGTH_RANGE: [number, number] = [55, 95];
// Fuller leaf — /9 gave ~16-20px full width (illegible thin line); /4.8
// gives ~30-40px full width, enough for the eye to register an enclosed
// area. Reads as less "olive-narrow" but a precise narrow leaf that can't
// be seen is worse than a fuller leaf that reads as a leaf.
const LEAF_MAX_HALF_WIDTH = (length: number) => length / 4.8;
// Spray geometry — directional cone. ~100° fan + 40° minimum separation
// (widened to clear the now-fuller shapes). Leaves fan outward in one
// general direction, biased off-perpendicular toward the curve's outside.
const SPRAY_ARC = Math.PI * 0.55;                         // ~100° fan
const SPRAY_MIN_SEP = (40 * Math.PI) / 180;              // 40° hard minimum
const SPRAY_JITTER = SPRAY_MIN_SEP * 0.6;                // capped under min sep
const SPRAY_BIAS_RANGE_DEG: [number, number] = [10, 20]; // outside-curve tilt per spray
const LEAVES_PER_SPRAY: [number, number] = [4, 5];
const MARGIN_NODE_COUNT = 4;      // smoother margin polyline, reads as a curve
const LEAF_JITTER_FRAC = 0.05;    // construction jitter = 5% of half-width
// Whisper-fill — extremely faint fill inside each leaf's own outline
// polygon (the boundary is still the confirmed-correct graph; this just
// stops the interior from being fully transparent). Gives the eye
// something to lock onto after three topology-correct passes that still
// didn't read as leaves at fine-line scale. Set to 0 to disable.
const LEAF_FILL_OPACITY = 0.06;

// ── Node sizes by role (uniform, not a continuous taper) ───────────────
// Stem nodes are the structural spine → largest. Leaf margin/midrib nodes
// are detail → medium. Each leaf's own tip → smallest. Applied uniformly
// regardless of position along the branch.
const NODE_SIZES = { stem: 5.5, leafMargin: 3, leafTip: 1.5 };
const NODE_OPACITY = { stem: 0.5, leaf: 0.4 };
type Depth = "fg" | "mid" | "bg"; // retained on node metadata; sizing is role-driven

// ── Edge tiers ──────────────────────────────────────────────────────────
// "stem" edges constitute the stem itself (node-to-node). The OUTLINE
// (left+right margins) is the strongest line in a leaf — it's what reads
// as the boundary; midrib and veins are interior detail, kept subordinate.
// (WebGL ignores per-line linewidth, so "weight" is carried by opacity
// under additive blending plus color value.)
type EdgeTier = "stem" | "leafMargin" | "leafMidrib" | "leafVein";
const TIER_OPACITY: Record<EdgeTier, number> = {
  stem: 0.28, leafMargin: 0.35, leafMidrib: 0.22, leafVein: 0.15,
};
const EDGE_OFFSET_RANGE: Record<EdgeTier, [number, number]> = {
  stem: [3, 7], leafMargin: [3, 6], leafMidrib: [2, 4], leafVein: [2, 5],
};
const EDGE_SEGMENTS = 8;

// Cross-spray bridges.
const BRIDGE_MAX = 5;
const BRIDGE_DIST = [60, 110];
const BRIDGE_OFFSET = [15, 20];
const BRIDGE_DASH = [4, 4];
const BRIDGE_OPACITY = 0.10;

const COLLISION_MARGIN = 60;
const AMBER_EVERY = 6;
const SPRITE_SCALE_FACTOR = 2.86;

// ── Motion (layered Perlin, collapsed per-leaf) ─────────────────────────
const WIND_AMP = { x: 8, y: 5 };
const WIND_RATE = 0.0003;
const SWAY_AMP = 0.05;            // rad (~2.9°) — gentle whole-leaf rotation
const SWAY_RATE = 0.0008;
const TREMOR_AMP = { x: 0.5, y: 0.5 }; // sub-perceptual, stays per-node
const TREMOR_RATE = 0.004;
const GUST_RATE = 0.00015;
const GUST_MAP: [number, number] = [0.3, 1.6];
const GUST_BRIGHT: [number, number] = [-0.08, 0.12];
const PROPAGATION_MS = 1800;
const SETTLE_LERP = 0.02;
const MOTION_LERP = 0.3;
// Stem wave (traveling, perpendicular).
const STEM_WAVE_CALM = 0.8;
const STEM_WAVE_GUST = 2.5;
const STEM_WAVE_PERIOD_MS = 12000;
const STEM_WAVE_PHASE_PER_T = 0.7;

// ── Attraction (per-leaf rigid pull) ────────────────────────────────────
const ATTRACTION_RADIUS = 180;
const ATTRACTION_MAX_SWAY = 0.35;  // rad (~20°) — max leaf lean toward cursor
const ATTRACTION_CONE = 0.8;       // rad (~46°) — half-angle cone; ignore cursor outside leaf's forward arc
const ATTRACTION_LERP = 0.15;

// ── Transitions ─────────────────────────────────────────────────────────
const ENTRANCE_TOTAL_MS = 3000;
const ENTRANCE_STEM_MS = 1600;
const ENTRANCE_REVEAL_WINDOW = 600;
const ENTRANCE_JITTER = 200;
const ANSWER_MOTION_AMP = 0.5;
const ANSWER_LERP_RATE = 1 / 800;
const RESTORE_LERP_RATE = 1 / 1000;

// ── Light leak ──────────────────────────────────────────────────────────
const LIGHTLEAK_OPACITY = 0.04;
const LIGHTLEAK_RADIUS_PX = 80;

// ── CSS var helpers ─────────────────────────────────────────────────────
function readColorVar(name: string, fallback: string): THREE.Color {
  if (typeof document === "undefined") return new THREE.Color(fallback);
  const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return new THREE.Color(raw || fallback);
}

// ── RNG + noise ─────────────────────────────────────────────────────────
function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function makeNoise1D(seed: number): (x: number) => number {
  const r = mulberry32(seed);
  const base = new Float32Array(256);
  for (let i = 0; i < 256; i++) base[i] = r() * 2 - 1;
  const perm = new Int32Array(512);
  for (let i = 0; i < 512; i++) perm[i] = i & 255;
  for (let i = 255; i > 0; i--) {
    const j = Math.floor(r() * (i + 1));
    const tmp = perm[i]; perm[i] = perm[j]; perm[j] = tmp;
  }
  const fade = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);
  return (x: number) => {
    const i = Math.floor(x) & 255;
    const f = x - Math.floor(x);
    const a = base[perm[i]];
    const b = base[perm[(i + 1) & 255]];
    const u = fade(f);
    return a + (b - a) * u;
  };
}
function mapRange(v: number, inMin: number, inMax: number, outMin: number, outMax: number): number {
  const t = (v - inMin) / (inMax - inMin);
  return outMin + (outMax - outMin) * Math.max(0, Math.min(1, t));
}

// ── Bezier helpers (viewport space, y down) ────────────────────────────
function bezierPoint(t: number, c: { P0: typeof P0; P1: typeof P0; P2: typeof P0; P3: typeof P0 }, out: THREE.Vector2): THREE.Vector2 {
  const mt = 1 - t;
  const x = mt*mt*mt*c.P0.x + 3*mt*mt*t*c.P1.x + 3*mt*t*t*c.P2.x + t*t*t*c.P3.x;
  const y = mt*mt*mt*c.P0.y + 3*mt*mt*t*c.P1.y + 3*mt*t*t*c.P2.y + t*t*t*c.P3.y;
  return out.set(x, y);
}
function bezierTangent(t: number, c: { P0: typeof P0; P1: typeof P0; P2: typeof P0; P3: typeof P0 }, out: THREE.Vector2): THREE.Vector2 {
  const mt = 1 - t;
  const x = 3*mt*mt*(c.P1.x - c.P0.x) + 6*mt*t*(c.P2.x - c.P1.x) + 3*t*t*(c.P3.x - c.P2.x);
  const y = 3*mt*mt*(c.P1.y - c.P0.y) + 6*mt*t*(c.P2.y - c.P1.y) + 3*t*t*(c.P3.y - c.P2.y);
  return out.set(x, y);
}

// Second derivative of the stem bezier at t — points toward the concave
// side (center of curvature). Used to pick the "outside" of the curve so
// sprays lean away from it.
function stemAccel(t: number, out: THREE.Vector2): THREE.Vector2 {
  const mt = 1 - t;
  const ax = 6 * mt * (P2.x - 2 * P1.x + P0.x) + 6 * t * (P3.x - 2 * P2.x + P1.x);
  const ay = 6 * mt * (P2.y - 2 * P1.y + P0.y) + 6 * t * (P3.y - 2 * P2.y + P1.y);
  return out.set(ax, ay);
}


// ── Leaf construction (beta-function width profile) ────────────────────
interface LeafNode {
  sprite: THREE.Sprite;
  material: THREE.SpriteMaterial;
  restRelative: { x: number; y: number }; // vs leaf attachPoint, never mutated
  depth: Depth;
  isAmber: boolean;
  baseOpacity: number;
  baseSize: number;
  seed: number;
  appearAt: number;
  reveal: number;
}
interface LeafEdge { a: number; b: number; tier: EdgeTier; offset: number; } // indices within leaf.nodes
interface Leaf {
  attachT: number;
  attachIdx: number;       // index into global allNodes for the attach node
  axisAngle: number;
  length: number;
  maxHalfWidth: number;
  nodes: LeafNode[];
  edges: LeafEdge[];
  seed: number;
  attachmentIdx: number;   // which SPRAY_ATTACHMENTS entry (for wind/gust)
  // rigid-body motion state
  windOffset: THREE.Vector2;
  swayAngle: number;
  attractionOffset: THREE.Vector2;
  // smoothed targets (for settle)
  smoothWind: THREE.Vector2;
  smoothSway: number;
  // Whisper-fill mesh (faint polygon fill inside the leaf outline). Null
  // when LEAF_FILL_OPACITY === 0. Rigid-transformed with the leaf each frame.
  fillMesh: THREE.Mesh | null;
  fillMaterial: THREE.MeshBasicMaterial | null;
}

// Beta-function width profile — lanceolate (widest ~t=0.38, sharp tip).
const LEAF_ALPHA = 0.8;
const LEAF_BETA = 1.15;
const LEAF_PEAK_T = 0.38;
const LEAF_PEAK_SHAPE = Math.pow(LEAF_PEAK_T, LEAF_ALPHA) * Math.pow(1 - LEAF_PEAK_T, LEAF_BETA);
function leafWidthAt(t: number, maxHW: number): number {
  if (t <= 0 || t >= 1) return 0;
  const shaped = Math.pow(t, LEAF_ALPHA) * Math.pow(1 - t, LEAF_BETA);
  return maxHW * (shaped / LEAF_PEAK_SHAPE);
}

interface NodeMeta {
  sprite: THREE.Sprite;
  material: THREE.SpriteMaterial;
  depth: Depth;
  t: number;
  isAmber: boolean;
  leafIdx: number;          // -1 = stem-only
  baseOpacity: number;
  baseSize: number;
  seed: number;
  appearAt: number;
  reveal: number;
}

type Endpoint =
  | { kind: "node"; idx: number }
  | { kind: "stem"; t: number };

interface GlobalEdge { a: Endpoint; b: Endpoint; tier: EdgeTier; offset: number; }

export function OliveBranch({ intensity = 1.0 }: { intensity?: number }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const activeTargetRef = useRef(0);

  useEffect(() => {
    const el = canvasRef.current;
    if (!el) return;
    el.style.transition = "opacity 0.4s var(--ease-out)";
    el.style.opacity = String(intensity);
    activeTargetRef.current = intensity < 1.0 ? 1 : 0;
  }, [intensity]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const reduced = prefersReducedMotion();
    const touch = isTouchDevice();
    const rootRng = mulberry32(20260705);
    const noise = makeNoise1D(9123);

    // ── Renderer / scene / camera ───────────────────────────────────────
    const renderer = new THREE.WebGLRenderer({
      canvas, alpha: true, antialias: true, powerPreference: "high-performance",
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setClearColor(0x000000, 0);

    const scene = new THREE.Scene();
    const camera = new THREE.OrthographicCamera(0, window.innerWidth, 0, window.innerHeight, 0, 10);
    camera.position.set(0, 0, 1);
    scene.add(new THREE.AmbientLight(0xffffff, 0.6));

    // ── Colors ──────────────────────────────────────────────────────────
    const brandColor = readColorVar("--brand", "#8B5E3C");
    const amberColor = readColorVar("--accent-amber", "#C49A6C");
    const brandSoftColor = readColorVar("--brand-soft", "#D4B896");
    const borderColor = readColorVar("--border", "#D6CEC0");
    const tierColor: Record<EdgeTier, THREE.Color> = {
      stem: brandSoftColor.clone(),
      leafMargin: brandColor.clone(),
      leafMidrib: brandSoftColor.clone(),
      leafVein: borderColor.clone(),
    };

    // ── Soft radial-gradient sprite texture ─────────────────────────────
    const softTex = (() => {
      const c = document.createElement("canvas");
      c.width = 64; c.height = 64;
      const ctx = c.getContext("2d")!;
      const g = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
      g.addColorStop(0, "rgba(255,255,255,1)");
      g.addColorStop(0.7, "rgba(255,255,255,0)");
      g.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 64, 64);
      const tex = new THREE.CanvasTexture(c);
      tex.colorSpace = THREE.SRGBColorSpace;
      return tex;
    })();

    // ── Node bookkeeping ────────────────────────────────────────────────
    const allNodes: NodeMeta[] = [];
    let nodeCounter = 0;
    const isAmberFor = () => (nodeCounter++) % AMBER_EVERY === 0;

    function makeSprite(col: THREE.Color, opacity: number, sizePx: number): { sprite: THREE.Sprite; material: THREE.SpriteMaterial } {
      const material = new THREE.SpriteMaterial({
        map: softTex, color: col.clone(), transparent: true, opacity,
        depthWrite: false, blending: THREE.NormalBlending,
      });
      const sprite = new THREE.Sprite(material);
      const s = sizePx * SPRITE_SCALE_FACTOR;
      sprite.scale.set(s, s, 1);
      scene.add(sprite);
      return { sprite, material };
    }

    // ── Stem perpendicular at t ─────────────────────────────────────────
    const _tan = new THREE.Vector2();
    function stemPerpAt(t: number, out: THREE.Vector2): THREE.Vector2 {
      bezierTangent(t, STEM_A, _tan);
      const len = Math.hypot(_tan.x, _tan.y) || 1;
      out.set(-_tan.y / len, _tan.x / len);
      return out;
    }
    function stemTangentAt(t: number, out: THREE.Vector2): THREE.Vector2 {
      bezierTangent(t, STEM_A, out);
      const len = Math.hypot(out.x, out.y) || 1;
      out.x /= len; out.y /= len;
      return out;
    }
    // Unit vector pointing to the OUTSIDE of the stem's curve at t (the
    // convex side, opposite the center of curvature). Sprays lean this way
    // so they read as reaching outward from the branch, not sitting on top.
    const _acc = new THREE.Vector2();
    function stemOutsideDir(t: number, out: THREE.Vector2): THREE.Vector2 {
      stemTangentAt(t, out);                 // tangent (unit)
      const tx = out.x, ty = out.y;
      stemAccel(t, _acc);                    // acceleration → concave side
      let px = -ty, py = tx;                 // one perpendicular
      if (px * _acc.x + py * _acc.y > 0) { px = -px; py = -py; } // flip to outside
      return out.set(px, py);
    }

    // ── Phase A: stem nodes (the structural spine, largest nodes) ───────
    // Stem nodes are placed along the bezier; curved inter-node edges
    // (built later as tier "stem") constitute the visible stem. No separate
    // continuous stroke — the graph itself is the stem. Dense enough that
    // the edge sequence reads as a smooth sweep.
    const _bp = new THREE.Vector2();
    const stemNodeTs: number[] = [];
    for (let i = 0; i < STEM_NODE_COUNT; i++) {
      stemNodeTs.push(0.02 + (i / (STEM_NODE_COUNT - 1)) * 0.96);
    }
    const stemNodeStartIdx = allNodes.length;
    stemNodeTs.forEach((t, i) => {
      const isAmber = isAmberFor();
      const size = NODE_SIZES.stem;
      const opacity = NODE_OPACITY.stem;
      const col = isAmber ? amberColor : brandColor;
      const { sprite, material } = makeSprite(col, opacity, size);
      bezierPoint(t, STEM_A, _bp);
      sprite.position.set(_bp.x * window.innerWidth, _bp.y * window.innerHeight, 0);
      const seed = 9000 + i * 13;
      allNodes.push({
        sprite, material, depth: "fg", t, isAmber, leafIdx: -1,
        baseOpacity: opacity, baseSize: size, seed, appearAt: 0, reveal: 1,
      });
    });
    const stemNodeCount = allNodes.length - stemNodeStartIdx;

    // ── Stem ribbon (filled, tapered, variable-width) ──────────────────
    // 3 vertex columns per node: left (L), center (C), right (R).
    // Between consecutive nodes: 4 triangles forming two quads (L-C and C-R).
    // Vertex colors: edges = near-transparent brand, center = full fill
    // opacity * edgeFadeOpacity(t). GPU interpolation yields the
    // perpendicular cylindrical gradient — no custom shader needed.
    const ribbonVertCount = stemNodeCount * 3;
    const ribbonPositions = new Float32Array(ribbonVertCount * 3);
    const ribbonColors = new Float32Array(ribbonVertCount * 3);
    const ribbonIndices: number[] = [];
    for (let i = 0; i < stemNodeCount - 1; i++) {
      const l0 = i * 3, c0 = l0 + 1, r0 = l0 + 2;
      const l1 = l0 + 3, c1 = l1 + 1, r1 = l1 + 2;
      ribbonIndices.push(l0, c0, l1, c0, c1, l1);
      ribbonIndices.push(c0, r0, r1, c0, r1, c1);
    }
    const fillCol = brandSoftColor.clone().multiplyScalar(STEM_FILL_OPACITY);
    const edgeCol = brandSoftColor.clone().multiplyScalar(0.1);
    for (let i = 0; i < stemNodeCount; i++) {
      const t = stemNodeTs[i];
      const fade = edgeFadeOpacity(t);
      const cFade = fillCol.clone().multiplyScalar(fade);
      const eFade = edgeCol.clone().multiplyScalar(fade);
      const ci = i * 9;
      ribbonColors[ci] = eFade.r; ribbonColors[ci + 1] = eFade.g; ribbonColors[ci + 2] = eFade.b;
      ribbonColors[ci + 3] = cFade.r; ribbonColors[ci + 4] = cFade.g; ribbonColors[ci + 5] = cFade.b;
      ribbonColors[ci + 6] = eFade.r; ribbonColors[ci + 7] = eFade.g; ribbonColors[ci + 8] = eFade.b;
    }
    const ribbonGeo = new THREE.BufferGeometry();
    ribbonGeo.setAttribute("position", new THREE.BufferAttribute(ribbonPositions, 3));
    ribbonGeo.setAttribute("color", new THREE.BufferAttribute(ribbonColors, 3));
    ribbonGeo.setIndex(ribbonIndices);
    const ribbonMat = new THREE.MeshBasicMaterial({
      vertexColors: true, transparent: true, opacity: 1,
      side: THREE.DoubleSide, depthWrite: false, blending: THREE.NormalBlending,
    });
    const ribbonMesh = new THREE.Mesh(ribbonGeo, ribbonMat);
    scene.add(ribbonMesh);

    // Pre-compute stem node tangents + perpendiculars once (reused each
    // frame for the ribbon outline, which is rebuilt from live positions).
    const stemTangents: THREE.Vector2[] = [];
    const stemPerps: THREE.Vector2[] = [];
    for (let i = 0; i < stemNodeCount; i++) {
      stemTangentAt(stemNodeTs[i], _tan);
      stemTangents.push(new THREE.Vector2(_tan.x, _tan.y));
      stemPerps.push(new THREE.Vector2(-_tan.y, _tan.x));
    }

    function updateStemRibbon(stemReveal: number) {
      const pos = ribbonGeo.attributes.position.array as Float32Array;
      for (let i = 0; i < stemNodeCount; i++) {
        const n = allNodes[stemNodeStartIdx + i];
        const perp = stemPerps[i];
        const hw = stemWidthAt(stemNodeTs[i]) * 0.5;
        const cx = n.sprite.position.x, cy = n.sprite.position.y;
        const lx = cx + perp.x * hw, ly = cy + perp.y * hw;
        const rx = cx - perp.x * hw, ry = cy - perp.y * hw;
        const pi = i * 9;
        pos[pi] = lx; pos[pi + 1] = ly; pos[pi + 2] = 0;
        pos[pi + 3] = cx; pos[pi + 4] = cy; pos[pi + 5] = 0;
        pos[pi + 6] = rx; pos[pi + 7] = ry; pos[pi + 8] = 0;
      }
      ribbonGeo.attributes.position.needsUpdate = true;
      ribbonMat.opacity = THREE.MathUtils.clamp(stemReveal, 0.02, 1);
    }
    // Seed initial positions so staticFrame / first frame can use them.
    updateStemRibbon(1);

    // ── Leaf construction (twin bezier margins, beta width profile) ─────
    // Reused unchanged from the prior pass; only the callers differ — now
    // invoked once per leaf within a spray rather than once per attachment.
    const leaves: Leaf[] = [];

    function buildLeaf(attachPx: THREE.Vector3, axisAngle: number, length: number, seed: number, attachT: number, attachmentIdx: number): Leaf {
      const lrng = mulberry32(seed);
      const axis = { x: Math.cos(axisAngle), y: Math.sin(axisAngle) };
      const perp = { x: -axis.y, y: axis.x };
      const maxHW = LEAF_MAX_HALF_WIDTH(length);

      // Node layout: [0]=attach, [1..4]=midrib interior, [5]=tip,
      //              [6..9]=left margin interior, [10..13]=right margin interior
      // restRelative stored vs attachPx.
      const restRel: { x: number; y: number }[] = [];
      const depthAssign: Depth[] = [];
      // attach node
      restRel.push({ x: 0, y: 0 });
      depthAssign.push("fg");
      // midrib interior + tip
      for (let i = 1; i <= MARGIN_NODE_COUNT; i++) {
        const t = i / (MARGIN_NODE_COUNT + 1);
        restRel.push({ x: axis.x * length * t, y: axis.y * length * t });
        depthAssign.push(i === MARGIN_NODE_COUNT ? "fg" : "mid");
      }
      // tip — the single shared terminus. Left margin, right margin, and
      // midrib all edge into this same node (tipIdx), so the three converge
      // at one exact coordinate → clean sharp point, no split/blunt tip.
      restRel.push({ x: axis.x * length, y: axis.y * length });
      depthAssign.push("fg");
      const tipIdx = MARGIN_NODE_COUNT + 1; // shared by all three chains below
      // left + right margin interior
      for (let i = 1; i <= MARGIN_NODE_COUNT; i++) {
        const t = i / (MARGIN_NODE_COUNT + 1);
        const center = { x: axis.x * length * t, y: axis.y * length * t };
        const w = leafWidthAt(t, maxHW);
        const jL = (lrng() - 0.5) * maxHW * LEAF_JITTER_FRAC;
        const jR = (lrng() - 0.5) * maxHW * LEAF_JITTER_FRAC;
        restRel.push({ x: center.x + perp.x * (w + jL), y: center.y + perp.y * (w + jL) });
        depthAssign.push("mid");
        restRel.push({ x: center.x - perp.x * (w + jR), y: center.y - perp.y * (w + jR) });
        depthAssign.push(i <= 2 ? "bg" : "mid");
      }

      // Build node sprites — size by role, uniform (no continuous taper):
      //   attach (base) + midrib/margin interior → leafMargin
      //   tip → leafTip (smallest)
      const leafNodes: LeafNode[] = [];
      restRel.forEach((rel, i) => {
        const isAmber = isAmberFor();
        const depth = depthAssign[i];
        const isTip = i === tipIdx;
        const size = isTip ? NODE_SIZES.leafTip : NODE_SIZES.leafMargin;
        const opacity = NODE_OPACITY.leaf;
        const col = isAmber ? amberColor : brandSoftColor;
        const { sprite, material } = makeSprite(col, opacity, size);
        sprite.position.set(attachPx.x + rel.x, attachPx.y + rel.y, 0);
        leafNodes.push({
          sprite, material, restRelative: { x: rel.x, y: rel.y }, depth, isAmber,
          baseOpacity: opacity, baseSize: size,
          seed: seed * 1000 + i * 7 + 3, appearAt: 0, reveal: 1,
        });
        allNodes.push({
          sprite, material, depth, t: attachT, isAmber, leafIdx: leaves.length,
          baseOpacity: opacity, baseSize: size,
          seed: seed * 1000 + i * 7 + 3, appearAt: 0, reveal: 1,
        });
      });

      // Edges (within-leaf). Indices into leafNodes. Starts are derived from
      // MARGIN_NODE_COUNT so the chain stays correct at any node budget.
      const leftStart = MARGIN_NODE_COUNT + 2;   // first left-margin interior node
      const rightStart = leftStart + MARGIN_NODE_COUNT;
      const edges: LeafEdge[] = [];
      const offFor = (tier: EdgeTier, eIdx: number) => {
        const [lo, hi] = EDGE_OFFSET_RANGE[tier];
        return (lo + mulberry32(eIdx * 31 + 7)() * (hi - lo)) * (mulberry32(eIdx * 17 + 3)() < 0.5 ? -1 : 1);
      };
      let ei = 0;
      // left margin chain: 0 → leftStart → ... → tip
      for (let i = 0; i < MARGIN_NODE_COUNT; i++) {
        const a = i === 0 ? 0 : leftStart + (i - 1);
        const b = leftStart + i;
        edges.push({ a, b, tier: "leafMargin", offset: offFor("leafMargin", ei++) });
      }
      edges.push({ a: leftStart + MARGIN_NODE_COUNT - 1, b: tipIdx, tier: "leafMargin", offset: offFor("leafMargin", ei++) });
      // right margin chain: 0 → rightStart → ... → tip
      for (let i = 0; i < MARGIN_NODE_COUNT; i++) {
        const a = i === 0 ? 0 : rightStart + (i - 1);
        const b = rightStart + i;
        edges.push({ a, b, tier: "leafMargin", offset: offFor("leafMargin", ei++) });
      }
      edges.push({ a: rightStart + MARGIN_NODE_COUNT - 1, b: tipIdx, tier: "leafMargin", offset: offFor("leafMargin", ei++) });
      // midrib: 0 → 1 → ... → tip
      for (let i = 0; i <= MARGIN_NODE_COUNT; i++) {
        edges.push({ a: i, b: i + 1, tier: "leafMidrib", offset: offFor("leafMidrib", ei++) });
      }
      // 2 side veins from midrib[2] to left[1] and right[1]
      edges.push({ a: 2, b: leftStart + 1, tier: "leafVein", offset: offFor("leafVein", ei++) });
      edges.push({ a: 2, b: rightStart + 1, tier: "leafVein", offset: offFor("leafVein", ei++) });

      // Whisper-fill — the closed polygon formed by the left margin → tip
      // → right margin (reversed) → base. Same vertices the edges already
      // use; no new geometry definition. Faint brand-soft fill so the eye
      // registers an enclosed area, not just a wireframe. Disabled when
      // LEAF_FILL_OPACITY === 0. Rigid-transformed each frame (no tremor).
      let fillMesh: THREE.Mesh | null = null;
      let fillMaterial: THREE.MeshBasicMaterial | null = null;
      if (LEAF_FILL_OPACITY > 0) {
        const shape = new THREE.Shape();
        shape.moveTo(restRel[0].x, restRel[0].y);
        // left margin interior → tip
        for (let i = 0; i < MARGIN_NODE_COUNT; i++) shape.lineTo(restRel[leftStart + i].x, restRel[leftStart + i].y);
        shape.lineTo(restRel[tipIdx].x, restRel[tipIdx].y);
        // right margin interior reversed → back to base
        for (let i = MARGIN_NODE_COUNT - 1; i >= 0; i--) shape.lineTo(restRel[rightStart + i].x, restRel[rightStart + i].y);
        shape.lineTo(restRel[0].x, restRel[0].y);
        const fillGeo = new THREE.ShapeGeometry(shape);
        fillMaterial = new THREE.MeshBasicMaterial({
          color: brandSoftColor.clone(), transparent: true, opacity: LEAF_FILL_OPACITY,
          side: THREE.DoubleSide, depthWrite: false, blending: THREE.NormalBlending,
        });
        fillMesh = new THREE.Mesh(fillGeo, fillMaterial);
        fillMesh.position.set(attachPx.x, attachPx.y, 0);
        // Geometry already encodes axisAngle (restRel uses the axis vector),
        // so rest rotation is 0; transformLeaf applies swayAngle each frame.
        fillMesh.rotation.z = 0;
        scene.add(fillMesh);
      }

      return {
        attachT, attachIdx: allNodes.length - restRel.length, axisAngle, length, maxHalfWidth: maxHW,
        nodes: leafNodes, edges, seed, attachmentIdx,
        windOffset: new THREE.Vector2(), swayAngle: 0, attractionOffset: new THREE.Vector2(),
        smoothWind: new THREE.Vector2(), smoothSway: 0,
        fillMesh, fillMaterial,
      };
    }

    // ── Spray construction — directional cone, not radial symmetry ──────
    // Each stem attachment point fans a narrow cone of 4-6 leaves sharing
    // one origin. `sprayBaseAngle` already encodes the outside-curve
    // direction + bias; leaves fan ±SPRAY_ARC/2 around it. Even angular
    // spacing + jitter capped well under SPRAY_MIN_SEP guarantees leaves in
    // the same spray never overlap.
    function buildLeafSpray(attachPx: THREE.Vector3, sprayBaseAngle: number, seed: number, attachT: number, attachmentIdx: number): Leaf[] {
      const rng = mulberry32(seed);
      const leafCount = LEAVES_PER_SPRAY[0] + Math.floor(rng() * (LEAVES_PER_SPRAY[1] - LEAVES_PER_SPRAY[0] + 1)); // 3-4 leaves per spray
      const sprayLeaves: Leaf[] = [];
      for (let i = 0; i < leafCount; i++) {
        const evenSpacing = (i / (leafCount - 1) - 0.5) * SPRAY_ARC;
        const jitter = (rng() - 0.5) * SPRAY_JITTER;
        const axisAngle = sprayBaseAngle + evenSpacing + jitter;
        const length = LEAF_LENGTH_RANGE[0] + rng() * (LEAF_LENGTH_RANGE[1] - LEAF_LENGTH_RANGE[0]);
        const leafSeed = seed * 100 + i;
        sprayLeaves.push(buildLeaf(attachPx, axisAngle, length, leafSeed, attachT, attachmentIdx));
      }
      return sprayLeaves;
    }

    // Place a directional spray at each (irregular) attachment point. The
    // cone leans to the outside of the stem's curve, biased 10-20° off the
    // perpendicular toward the tip direction so sprays read as reaching
    // outward along the branch, not sitting symmetrically on top of it.
    const _out = new THREE.Vector2();
    const _tan2 = new THREE.Vector2();
    SPRAY_ATTACHMENTS.forEach((att, ai) => {
      bezierPoint(att.t, STEM_A, _bp);
      const attachPx = new THREE.Vector3(_bp.x * window.innerWidth, _bp.y * window.innerHeight, 0);
      stemOutsideDir(att.t, _out);          // unit vector, convex side
      stemTangentAt(att.t, _tan2);          // unit vector, tipward along stem
      // Tilt the outside direction toward the tangent by a seeded 10-20°,
      // giving the directional lean (reaching outward + along the branch).
      const biasDeg = SPRAY_BIAS_RANGE_DEG[0] + rootRng() * (SPRAY_BIAS_RANGE_DEG[1] - SPRAY_BIAS_RANGE_DEG[0]);
      const k = Math.tan((biasDeg * Math.PI) / 180);
      const bx = _out.x + k * _tan2.x;
      const by = _out.y + k * _tan2.y;
      const sprayBaseAngle = Math.atan2(by, bx);
      const sprayLeaves = buildLeafSpray(attachPx, sprayBaseAngle, att.seed, att.t, ai);
      leaves.push(...sprayLeaves);
    });

    // ── Global edges ────────────────────────────────────────────────────
    // Stem is now a filled ribbon (ribbonMesh); NO stem→leaf connector:
    // a leaf's base node IS the stem coordinate, so its midrib and margins
    // begin exactly there with no intermediate segment.
    const globalEdges: GlobalEdge[] = [];
    // Within-leaf edges → global node indices.
    leaves.forEach((leaf) => {
      const base = leaf.attachIdx;
      leaf.edges.forEach((e) => {
        globalEdges.push({
          a: { kind: "node", idx: base + e.a },
          b: { kind: "node", idx: base + e.b },
          tier: e.tier,
          offset: e.offset,
        });
      });
    });

    // Solid edge buffer
    const edgeGeo = new THREE.BufferGeometry();
    const edgePositions = new Float32Array(globalEdges.length * EDGE_SEGMENTS * 2 * 3);
    const edgeColors = new Float32Array(globalEdges.length * EDGE_SEGMENTS * 2 * 3);
    edgeGeo.setAttribute("position", new THREE.BufferAttribute(edgePositions, 3));
    edgeGeo.setAttribute("color", new THREE.BufferAttribute(edgeColors, 3));
    const edgeMat = new THREE.LineBasicMaterial({
      vertexColors: true, transparent: true, opacity: 1,
      blending: THREE.AdditiveBlending, depthWrite: false,
    });
    const edgeLines = new THREE.LineSegments(edgeGeo, edgeMat);
    scene.add(edgeLines);

    // ── Cross-leaf bridges (dashed) ─────────────────────────────────────
    const bridgeGeo = new THREE.BufferGeometry();
    const bridgeMat = new THREE.LineDashedMaterial({
      color: borderColor, transparent: true, opacity: BRIDGE_OPACITY,
      dashSize: BRIDGE_DASH[0], gapSize: BRIDGE_DASH[1],
      depthWrite: false, blending: THREE.NormalBlending,
    });
    const bridgeLine = new THREE.LineSegments(bridgeGeo, bridgeMat);
    scene.add(bridgeLine);
    interface BridgeDef { a: number; b: number; offset: number; }
    let bridges: BridgeDef[] = [];
    function buildBridges() {
      // Candidate pairs across leaves at adjacent attachment points.
      const pairs: { a: number; b: number; d: number }[] = [];
      for (let ai = 0; ai < SPRAY_ATTACHMENTS.length - 1; ai++) {
        const A = leaves.filter((l) => l.attachmentIdx === ai).flatMap((l) => l.nodes.map((_, ni) => l.attachIdx + ni));
        const B = leaves.filter((l) => l.attachmentIdx === ai + 1).flatMap((l) => l.nodes.map((_, ni) => l.attachIdx + ni));
        for (const a of A) for (const b of B) {
          const na = allNodes[a], nb = allNodes[b];
          const d = Math.hypot(na.sprite.position.x - nb.sprite.position.x, na.sprite.position.y - nb.sprite.position.y);
          if (d >= BRIDGE_DIST[0] && d <= BRIDGE_DIST[1]) pairs.push({ a, b, d });
        }
      }
      pairs.sort((p, q) => p.d - q.d);
      bridges = pairs.slice(0, BRIDGE_MAX).map((p) => ({
        a: p.a, b: p.b,
        offset: (BRIDGE_OFFSET[0] + rootRng() * (BRIDGE_OFFSET[1] - BRIDGE_OFFSET[0])) * (rootRng() < 0.5 ? -1 : 1),
      }));
      const pos = new Float32Array(bridges.length * EDGE_SEGMENTS * 2 * 3);
      bridgeGeo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      bridgeGeo.attributes.position.needsUpdate = true;
      bridgeLine.computeLineDistances();
    }
    buildBridges();

    // ── Light leak per attachment point ─────────────────────────────────
    const leakSprites: THREE.Sprite[] = [];
    SPRAY_ATTACHMENTS.forEach(() => {
      const mat = new THREE.SpriteMaterial({
        map: softTex, color: amberColor.clone(), transparent: true,
        opacity: LIGHTLEAK_OPACITY, depthWrite: false, blending: THREE.AdditiveBlending,
      });
      const spr = new THREE.Sprite(mat);
      const s = LIGHTLEAK_RADIUS_PX * 2 * SPRITE_SCALE_FACTOR;
      spr.scale.set(s, s, 1);
      scene.add(spr);
      leakSprites.push(spr);
    });

    // ── Joint accent — one per spray, anchored to the stem attach point ─
    // A stem-sized brand node sitting exactly on the stem at the spray's
    // origin. Visually fuses leaves to the branch and confirms the spray
    // rides the same coordinate the stem wave moves each frame. Same size
    // as the structural stem nodes (NODE_SIZES.stem) so the anchor reads as
    // part of the spine, not a separate accent.
    const jointSprites: THREE.Sprite[] = [];
    SPRAY_ATTACHMENTS.forEach(() => {
      const mat = new THREE.SpriteMaterial({
        map: softTex, color: brandColor.clone(), transparent: true,
        opacity: NODE_OPACITY.stem, depthWrite: false, blending: THREE.NormalBlending,
      });
      const spr = new THREE.Sprite(mat);
      const s = NODE_SIZES.stem * SPRITE_SCALE_FACTOR;
      spr.scale.set(s, s, 1);
      scene.add(spr);
      jointSprites.push(spr);
    });

    // ── Entrance schedule ───────────────────────────────────────────────
    const startMs = performance.now();
    const sprayCount = SPRAY_ATTACHMENTS.length;
    leaves.forEach((leaf) => {
      const stemAppear = (leaf.attachmentIdx / sprayCount) * ENTRANCE_STEM_MS;
      leaf.nodes.forEach((n, ni) => {
        n.appearAt = stemAppear + (rootRng() - 0.5) * 2 * ENTRANCE_JITTER + ni * 20;
        allNodes[leaf.attachIdx + ni].appearAt = n.appearAt;
      });
    });
    if (reduced) allNodes.forEach((n) => { n.reveal = 1; });

    // ── Collision verification ──────────────────────────────────────────
    // Protected zones span all readable text — wordmark, tagline, input, and
    // chips — since sprays now reach 55-95px per leaf (~160-190px spray
    // diameter) and can intrude on any of them.
    function gatherProtectedZones(): DOMRect[] {
      const rects: DOMRect[] = [];
      const push = (el: Element | null) => {
        if (el) rects.push(el.getBoundingClientRect());
      };
      push(document.querySelector("[data-anim='wordmark']"));
      push(document.querySelector("[data-anim='tagline']"));
      push(document.querySelector("[data-anim='input']"));
      document.querySelectorAll<HTMLElement>("[data-anim='chip']").forEach((c) => rects.push(c.getBoundingClientRect()));
      return rects;
    }
    function expandedRect(r: DOMRect) {
      return {
        left: r.left - COLLISION_MARGIN, right: r.right + COLLISION_MARGIN,
        top: r.top - COLLISION_MARGIN, bottom: r.bottom + COLLISION_MARGIN,
      };
    }
    function pointInAnyZone(p: { x: number; y: number }, zones: DOMRect[]): boolean {
      for (const r of zones) {
        const exp = expandedRect(r);
        if (p.x >= exp.left && p.x <= exp.right && p.y >= exp.top && p.y <= exp.bottom) return true;
      }
      return false;
    }
    function verifyNoCollision(positions: { x: number; y: number }[]): boolean {
      const zones = gatherProtectedZones();
      if (zones.length === 0) return true;
      let collisions = 0;
      for (const p of positions) {
        if (pointInAnyZone(p, zones)) collisions++;
      }
      if (collisions > 0) {
        console.warn(`Branch collision: ${collisions} node(s) within protected text zones + ${COLLISION_MARGIN}px margin.`);
      }
      return collisions === 0;
    }
    // Shift each spray's origin to clear any protected zone it intrudes on.
    // All leaves in a spray share one origin, so the whole spray moves as a
    // unit (rigid) — leaves keep their fan arrangement, just relocated.
    // Per the size-fix directive: shift only, never shrink — quietly scaling
    // a spray back down would undo the scale fix this pass is about. If a
    // spray truly can't be cleared by shifting, log it rather than shrink it.
    function resolveLeafCollisions() {
      const zones = gatherProtectedZones();
      if (zones.length === 0) return;
      // Group leaves by spray (attachmentIdx).
      const sprays = new Map<number, Leaf[]>();
      leaves.forEach((l) => {
        const arr = sprays.get(l.attachmentIdx) ?? [];
        arr.push(l);
        sprays.set(l.attachmentIdx, arr);
      });
      for (const [, sprayLeaves] of sprays) {
        const sample = sprayLeaves[0];
        const perp = stemPerpAt(sample.attachT, new THREE.Vector2());
        const tang = stemTangentAt(sample.attachT, new THREE.Vector2());
        const maxLen = sprayLeaves.reduce((m, l) => Math.max(m, l.length), 0);
        const sprayNodes = sprayLeaves.flatMap((l) => l.nodes);
        let shift = new THREE.Vector3();
        let tries = 0;
        while (tries < 40) {
          const anyInside = sprayNodes.some((n) =>
            pointInAnyZone({ x: n.sprite.position.x + shift.x, y: n.sprite.position.y + shift.y }, zones),
          );
          if (!anyInside) break;
          // Candidate moves along both the stem perpendicular (sideways off
          // the branch) AND the stem tangent (toward base/tip). Pick the
          // direction that clears the most nodes. Step grows each attempt.
          const step = (maxLen + 20) * (tries + 1) * 0.5;
          const candidates = [
            new THREE.Vector3(perp.x * step, perp.y * step, 0),
            new THREE.Vector3(-perp.x * step, -perp.y * step, 0),
            new THREE.Vector3(tang.x * step, tang.y * step, 0),
            new THREE.Vector3(-tang.x * step, -tang.y * step, 0),
          ];
          let best = shift;
          let bestCount = sprayNodes.filter((n) => pointInAnyZone({ x: n.sprite.position.x + best.x, y: n.sprite.position.y + best.y }, zones)).length;
          for (const c of candidates) {
            const cnt = sprayNodes.filter((n) => pointInAnyZone({ x: n.sprite.position.x + c.x, y: n.sprite.position.y + c.y }, zones)).length;
            if (cnt < bestCount) { bestCount = cnt; best = c; }
          }
          shift = best;
          tries++;
        }
        if (shift.lengthSq() > 0) {
          sprayNodes.forEach((n) => n.sprite.position.add(shift));
        }
        // Final verification — if still intruding, warn (do NOT shrink).
        const stillInside = sprayNodes.some((n) => pointInAnyZone({ x: n.sprite.position.x, y: n.sprite.position.y }, zones));
        if (stillInside) {
          console.warn(`Spray at t=${sample.attachT.toFixed(2)} could not be shifted clear of protected zones; leaving at full size.`);
        }
      }
    }
    resolveLeafCollisions();
    buildBridges();

    // ── Resolve endpoint world position ─────────────────────────────────
    function resolveEndpoint(ep: Endpoint, time: number, stemGustFactor: number, motionAmp: number, out: THREE.Vector3): THREE.Vector3 {
      if (ep.kind === "node") {
        const n = allNodes[ep.idx];
        return out.set(n.sprite.position.x, n.sprite.position.y, 0);
      }
      bezierPoint(ep.t, STEM_A, _bp);
      const W = window.innerWidth, H = window.innerHeight;
      stemPerpAt(ep.t, _tan);
      const amp = THREE.MathUtils.lerp(STEM_WAVE_CALM, STEM_WAVE_GUST, stemGustFactor) * motionAmp;
      const wave = Math.sin((time / STEM_WAVE_PERIOD_MS) * Math.PI * 2 + ep.t * STEM_WAVE_PHASE_PER_T) * amp;
      return out.set(_bp.x * W + _tan.x * wave, _bp.y * H + _tan.y * wave, 0);
    }

    // ── Edge sync (curved, tiered, deterministic offsets) ───────────────
    const _ea = new THREE.Vector3();
    const _eb = new THREE.Vector3();
    function writeEdges(time: number, stemGustFactor: number, motionAmp: number, reveal: number) {
      for (let e = 0; e < globalEdges.length; e++) {
        const def = globalEdges[e];
        resolveEndpoint(def.a, time, stemGustFactor, motionAmp, _ea);
        resolveEndpoint(def.b, time, stemGustFactor, motionAmp, _eb);
        const mx = (_ea.x + _eb.x) * 0.5, my = (_ea.y + _eb.y) * 0.5;
        const dx = _eb.x - _ea.x, dy = _eb.y - _ea.y;
        const pl = Math.hypot(dx, dy) || 1;
        const cx = mx + (-dy / pl) * def.offset;
        const cy = my + (dx / pl) * def.offset;
        const op = TIER_OPACITY[def.tier] * reveal;
        const col = tierColor[def.tier];
        const cr = col.r * op, cg = col.g * op, cb = col.b * op;
        const o = e * EDGE_SEGMENTS * 2 * 3;
        for (let s = 0; s < EDGE_SEGMENTS; s++) {
          const t0 = s / EDGE_SEGMENTS, t1 = (s + 1) / EDGE_SEGMENTS;
          const m0 = 1 - t0, m1 = 1 - t1;
          const x0 = m0 * m0 * _ea.x + 2 * m0 * t0 * cx + t0 * t0 * _eb.x;
          const y0 = m0 * m0 * _ea.y + 2 * m0 * t0 * cy + t0 * t0 * _eb.y;
          const x1 = m1 * m1 * _ea.x + 2 * m1 * t1 * cx + t1 * t1 * _eb.x;
          const y1 = m1 * m1 * _ea.y + 2 * m1 * t1 * cy + t1 * t1 * _eb.y;
          const v0 = o + s * 6, v1 = v0 + 3;
          edgePositions[v0] = x0; edgePositions[v0 + 1] = y0; edgePositions[v0 + 2] = 0;
          edgePositions[v1] = x1; edgePositions[v1 + 1] = y1; edgePositions[v1 + 2] = 0;
          edgeColors[v0] = cr; edgeColors[v0 + 1] = cg; edgeColors[v0 + 2] = cb;
          edgeColors[v1] = cr; edgeColors[v1 + 1] = cg; edgeColors[v1 + 2] = cb;
        }
      }
      edgeGeo.attributes.position.needsUpdate = true;
      edgeGeo.attributes.color.needsUpdate = true;
    }

    function writeBridges(time: number, stemGustFactor: number, motionAmp: number) {
      const posAttr = bridgeGeo.getAttribute("position") as THREE.BufferAttribute;
      const arr = posAttr.array as Float32Array;
      let written = 0;
      for (const br of bridges) {
        resolveEndpoint({ kind: "node", idx: br.a }, time, stemGustFactor, motionAmp, _ea);
        resolveEndpoint({ kind: "node", idx: br.b }, time, stemGustFactor, motionAmp, _eb);
        const mx = (_ea.x + _eb.x) * 0.5, my = (_ea.y + _eb.y) * 0.5;
        const dx = _eb.x - _ea.x, dy = _eb.y - _ea.y;
        const pl = Math.hypot(dx, dy) || 1;
        const cx = mx + (-dy / pl) * br.offset;
        const cy = my + (dx / pl) * br.offset;
        for (let s = 0; s < EDGE_SEGMENTS; s++) {
          const t0 = s / EDGE_SEGMENTS, t1 = (s + 1) / EDGE_SEGMENTS;
          const m0 = 1 - t0, m1 = 1 - t1;
          arr[written++] = m0 * m0 * _ea.x + 2 * m0 * t0 * cx + t0 * t0 * _eb.x;
          arr[written++] = m0 * m0 * _ea.y + 2 * m0 * t0 * cy + t0 * t0 * _eb.y;
          arr[written++] = 0;
          arr[written++] = m1 * m1 * _ea.x + 2 * m1 * t1 * cx + t1 * t1 * _eb.x;
          arr[written++] = m1 * m1 * _ea.y + 2 * m1 * t1 * cy + t1 * t1 * _eb.y;
          arr[written++] = 0;
        }
      }
      posAttr.needsUpdate = true;
      bridgeLine.computeLineDistances();
    }

    // ── Stem node update (positions the spine nodes + entrance reveal) ──
    // The stem is rendered as node-to-node edges (tier "stem" in
    // globalEdges), drawn by writeEdges from these sprite positions. Here we
    // only advance each stem node along the bezier with the traveling wave
    // and apply base→tip entrance reveal. No separate stroke object.
    function updateStemNodes(time: number, stemGustFactor: number, motionAmp: number, stemReveal: number) {
      const W = window.innerWidth, H = window.innerHeight;
      const amp = THREE.MathUtils.lerp(STEM_WAVE_CALM, STEM_WAVE_GUST, stemGustFactor) * motionAmp;
      for (let i = 0; i < stemNodeCount; i++) {
        const n = allNodes[stemNodeStartIdx + i];
        const t = stemNodeTs[i];
        bezierPoint(t, STEM_A, _bp);
        stemPerpAt(t, _tan);
        const wave = Math.sin((time / STEM_WAVE_PERIOD_MS) * Math.PI * 2 + t * STEM_WAVE_PHASE_PER_T) * amp;
        const x = _bp.x * W + _tan.x * wave;
        const y = _bp.y * H + _tan.y * wave;
        n.sprite.position.set(x, y, 0);
        // Base→tip entrance reveal; reaches 1 for every node once
        // stemReveal = 1 (the old (stemReveal-t)*8 left the tip node dim).
        const vis = THREE.MathUtils.clamp(stemReveal * 2 - t, 0, 1);
        n.reveal = vis;
        const s = n.baseSize * SPRITE_SCALE_FACTOR * vis;
        n.sprite.scale.set(s, s, 1);
        const col = n.isAmber ? amberColor : brandColor;
        n.material.color.copy(col);
        n.material.opacity = THREE.MathUtils.clamp(n.baseOpacity, 0.02, 1) * vis;
      }
    }

    // ── Rigid-body leaf transform ───────────────────────────────────────
    // attachPx = stem point at leaf.attachT (with wave) — recomputed each frame.
    // worldNode = attachPx + windOffset + attractionOffset + rotate(restRelative, swayAngle) + tremor
    function transformLeaf(leaf: Leaf, stemWavePoint: THREE.Vector3, time: number, motionAmp: number) {
      const cos = Math.cos(leaf.swayAngle);
      const sin = Math.sin(leaf.swayAngle);
      const wx = leaf.windOffset.x * motionAmp;
      const wy = leaf.windOffset.y * motionAmp;
      const ox = stemWavePoint.x + wx;
      const oy = stemWavePoint.y + wy;
      for (let i = 0; i < leaf.nodes.length; i++) {
        const n = leaf.nodes[i];
        const rel = n.restRelative;
        const rx = rel.x * cos - rel.y * sin;
        const ry = rel.x * sin + rel.y * cos;
        // sub-perceptual tremor (per-node, ±0.5px)
        const tremorX = noise(n.seed + time * TREMOR_RATE) * TREMOR_AMP.x;
        const tremorY = noise(n.seed + 50 + time * TREMOR_RATE) * TREMOR_AMP.y;
        const px = ox + rx + tremorX;
        const py = oy + ry + tremorY;
        n.sprite.position.set(px, py, 0);
        // reveal scale
        const s = n.baseSize * SPRITE_SCALE_FACTOR * n.reveal;
        n.sprite.scale.set(s, s, 1);
        n.material.opacity = THREE.MathUtils.clamp(n.baseOpacity, 0.02, 1) * n.reveal;
      }
      // Rigid-transform the whisper-fill with the leaf: same origin + sway
      // rotation (tremor is sub-perceptual, ignored for the fill). The fill
      // geometry is the leaf's own outline polygon, so it stays locked to
      // the margin edges — never drifts independently.
      if (leaf.fillMesh && leaf.fillMaterial) {
        leaf.fillMesh.position.set(ox, oy, 0);
        leaf.fillMesh.rotation.z = leaf.swayAngle;
        // reveal = min of the leaf's node reveals (whole-leaf entrance)
        let rev = 1;
        for (const n of leaf.nodes) { if (n.reveal < rev) rev = n.reveal; }
        leaf.fillMaterial.opacity = LEAF_FILL_OPACITY * rev;
      }
    }

    // ── Mouse / attraction ──────────────────────────────────────────────
    const mouseWorld = new THREE.Vector3(-9999, -9999, 0);
    const onPointerMove = (e: PointerEvent) => mouseWorld.set(e.clientX, e.clientY, 0);
    if (!touch) window.addEventListener("pointermove", onPointerMove, { passive: true });

    // ── Tab-visibility pause ────────────────────────────────────────────
    let tabHidden = false;
    const onVisibility = () => {
      tabHidden = document.hidden;
      if (!tabHidden && !reduced) { lastMs = performance.now(); raf = requestAnimationFrame(loop); }
    };
    document.addEventListener("visibilitychange", onVisibility);

    // ── Theme toggle ────────────────────────────────────────────────────
    const refreshColors = () => {
      brandColor.copy(readColorVar("--brand", "#8B5E3C"));
      amberColor.copy(readColorVar("--accent-amber", "#C49A6C"));
      brandSoftColor.copy(readColorVar("--brand-soft", "#D4B896"));
      borderColor.copy(readColorVar("--border", "#D6CEC0"));
      tierColor.stem.copy(brandSoftColor);
      tierColor.leafMargin.copy(brandColor);
      tierColor.leafMidrib.copy(brandSoftColor);
      tierColor.leafVein.copy(borderColor);
      bridgeMat.color.copy(borderColor);
      jointSprites.forEach((spr) => (spr.material as THREE.SpriteMaterial).color.copy(brandColor));
      leaves.forEach((l) => { if (l.fillMaterial) l.fillMaterial.color.copy(brandSoftColor); });
    };
    const themeObserver = new MutationObserver(refreshColors);
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    // ── Resize ──────────────────────────────────────────────────────────
    const onResize = () => {
      const W = window.innerWidth, H = window.innerHeight;
      renderer.setSize(W, H);
      camera.left = 0; camera.right = W; camera.top = 0; camera.bottom = H;
      camera.updateProjectionMatrix();
      // Leaves keep absolute px geometry (length/width in px). On resize,
      // re-base the attach point from t and let collision shift handle it.
      // (Leaf local geometry stays in px; only the stem anchor moves.)
      resolveLeafCollisions();
      buildBridges();
      requestAnimationFrame(() => {
        const pts = allNodes.map((n) => ({ x: n.sprite.position.x, y: n.sprite.position.y }));
        verifyNoCollision(pts);
      });
    };
    window.addEventListener("resize", onResize);

    // ── Static frame for reduced-motion ─────────────────────────────────
    const _stemPt = new THREE.Vector3();
    function staticFrame() {
      updateStemNodes(0, 0, 1, 1);
      updateStemRibbon(1);
      leaves.forEach((leaf) => {
        resolveEndpoint({ kind: "stem", t: leaf.attachT }, 0, 0, 1, _stemPt);
        transformLeaf(leaf, _stemPt, 0, 1);
      });
      writeEdges(0, 0, 1, 1);
      writeBridges(0, 0, 1);
      allNodes.forEach((n) => {
        // stem nodes (leafIdx === -1) are brand (structural); leaf vertex
        // nodes are brand-soft (detail) so they read as distinct dots.
        const base = n.leafIdx === -1 ? brandColor : brandSoftColor;
        const col = n.isAmber ? amberColor : base;
        n.material.color.copy(col);
      });
      leakSprites.forEach((spr, i) => {
        bezierPoint(SPRAY_ATTACHMENTS[i].t, STEM_A, _bp);
        spr.position.set(_bp.x * window.innerWidth, _bp.y * window.innerHeight, 0);
      });
      jointSprites.forEach((spr, i) => {
        bezierPoint(SPRAY_ATTACHMENTS[i].t, STEM_A, _bp);
        spr.position.set(_bp.x * window.innerWidth, _bp.y * window.innerHeight, 0);
      });
      renderer.render(scene, camera);
    }
    if (reduced) staticFrame();

    // ── Render loop ─────────────────────────────────────────────────────
    let raf = 0;
    let lastMs = performance.now();
    let activeBlend = 0;
    const _sp = new THREE.Vector3();

    function loop() {
      if (reduced || tabHidden) return;
      raf = requestAnimationFrame(loop);
      const now = performance.now();
      const dt = Math.min(now - lastMs, 50);
      lastMs = now;
      const time = now - startMs;

      // Active blend tween
      const target = activeTargetRef.current;
      const rate = target > activeBlend ? ANSWER_LERP_RATE : RESTORE_LERP_RATE;
      activeBlend = THREE.MathUtils.lerp(activeBlend, target, Math.min(1, dt * rate));
      const motionAmp = THREE.MathUtils.lerp(1.0, ANSWER_MOTION_AMP, activeBlend);
      const attractionEnabled = activeBlend < 0.5;
      const colorBlend = activeBlend;

      // Entrance
      const entranceActive = !reduced && time < ENTRANCE_TOTAL_MS + 500;
      const stemReveal = reduced ? 1 : Math.min(1, time / ENTRANCE_STEM_MS);

      // Global stem gust
      const stemGustRaw = noise(5000 + time * GUST_RATE);
      const stemGustFactor = mapRange(stemGustRaw, -1, 1, 0, 1);

      // Per-attachment wind + gust (propagated base→tip)
      const attGust: { mult: number; raw: number; windX: number; windY: number; bright: number }[] = [];
      for (const att of SPRAY_ATTACHMENTS) {
        const windX = noise(att.seed + time * WIND_RATE) * WIND_AMP.x;
        const windY = noise(att.seed + 100 + time * WIND_RATE) * WIND_AMP.y;
        const idx = SPRAY_ATTACHMENTS.indexOf(att);
        const prop2 = idx * PROPAGATION_MS;
        const gustRaw = noise(att.seed + 500 + (time - prop2) * GUST_RATE);
        const gustMult = mapRange(gustRaw, -1, 1, GUST_MAP[0], GUST_MAP[1]);
        const gustBright = mapRange(gustRaw, -1, 1, GUST_BRIGHT[0], GUST_BRIGHT[1]);
        attGust.push({ mult: gustMult, raw: gustRaw, windX, windY, bright: gustBright });
      }

      // Per-leaf rigid-body motion
      for (let li = 0; li < leaves.length; li++) {
        const leaf = leaves[li];
        const g = attGust[leaf.attachmentIdx];
        // entrance reveal per leaf (all nodes share leaf reveal window)
        if (reduced) leaf.nodes.forEach((n) => { n.reveal = 1; });
        else if (entranceActive) {
          leaf.nodes.forEach((n) => {
            const p = (time - n.appearAt) / ENTRANCE_REVEAL_WINDOW;
            n.reveal = THREE.MathUtils.clamp(p, 0, 1);
          });
        } else leaf.nodes.forEach((n) => { n.reveal = 1; });

        // Targets: per-leaf wind (independent within a spray) + sway angle
        // (own phase via leaf.seed), both scaled by the shared attachment gust.
        const targetWindX = noise(leaf.seed + time * WIND_RATE) * WIND_AMP.x * g.mult;
        const targetWindY = noise(leaf.seed + 100 + time * WIND_RATE) * WIND_AMP.y * g.mult;
        const targetSway = noise(leaf.seed + 700 + time * SWAY_RATE) * SWAY_AMP * g.mult;
        // settle: damped pull when gust low
        const settleLerp = g.mult < 0.8 ? SETTLE_LERP : MOTION_LERP;
        leaf.smoothWind.x += (targetWindX - leaf.smoothWind.x) * settleLerp;
        leaf.smoothWind.y += (targetWindY - leaf.smoothWind.y) * settleLerp;
        leaf.smoothSway += (targetSway - leaf.smoothSway) * settleLerp;
        leaf.windOffset.copy(leaf.smoothWind);
        leaf.swayAngle = leaf.smoothSway;

        // Attraction: lean leaf toward cursor around its anchor. Leaf base
        // stays locked to the branch — rotation only.
        if (attractionEnabled && !touch) {
          const refX = allNodes[leaf.attachIdx].sprite.position.x;
          const refY = allNodes[leaf.attachIdx].sprite.position.y;
          const dx = mouseWorld.x - refX;
          const dy = mouseWorld.y - refY;
          const dist = Math.hypot(dx, dy);
          if (dist < ATTRACTION_RADIUS) {
            const falloff = 1 - Math.pow(dist / ATTRACTION_RADIUS, 2);
            const cursorAngle = Math.atan2(dx, dy);
            let delta = cursorAngle - leaf.axisAngle;
            while (delta > Math.PI) delta -= Math.PI * 2;
            while (delta < -Math.PI) delta += Math.PI * 2;
            if (Math.abs(delta) <= ATTRACTION_CONE) {
              delta = THREE.MathUtils.clamp(delta, -ATTRACTION_MAX_SWAY, ATTRACTION_MAX_SWAY);
              const target = delta * falloff;
              leaf.smoothSway += (target - leaf.smoothSway) * ATTRACTION_LERP;
            }
          }
        }

        // Resolve stem attach point (with wave) and transform the whole leaf
        resolveEndpoint({ kind: "stem", t: leaf.attachT }, time, stemGustFactor, motionAmp, _sp);
        transformLeaf(leaf, _sp, time, motionAmp);

        // Node colors + gust brightness
        leaf.nodes.forEach((n) => {
          const baseCol = n.isAmber ? amberColor : brandSoftColor;
          n.material.color.copy(baseCol).lerp(borderColor, colorBlend);
          n.material.opacity = THREE.MathUtils.clamp(n.baseOpacity + g.bright, 0.02, 1) * n.reveal;
        });
      }

      // Light leaks ride stem attach points + wind
      leakSprites.forEach((spr, i) => {
        const att = SPRAY_ATTACHMENTS[i];
        const g = attGust[i];
        resolveEndpoint({ kind: "stem", t: att.t }, time, stemGustFactor, motionAmp, _sp);
        spr.position.set(_sp.x + g.windX * g.mult * motionAmp, _sp.y + g.windY * g.mult * motionAmp, 0);
      });

      // Joint accents sit exactly on the stem attach point (with wave) —
      // same coordinate the spray origin resolves to, so the anchor is
      // visually fused to the stem and moves with stem sway.
      const jointReveal = reduced ? 1 : Math.min(1, time / ENTRANCE_TOTAL_MS);
      jointSprites.forEach((spr, i) => {
        const att = SPRAY_ATTACHMENTS[i];
        resolveEndpoint({ kind: "stem", t: att.t }, time, stemGustFactor, motionAmp, _sp);
        spr.position.set(_sp.x, _sp.y, 0);
        (spr.material as THREE.SpriteMaterial).opacity = NODE_OPACITY.stem * jointReveal;
      });

      // Stem ribbon + nodes + leaf edges + bridges
      const revealScale = reduced ? 1 : Math.min(1, time / ENTRANCE_TOTAL_MS);
      updateStemNodes(time, stemGustFactor, motionAmp, stemReveal);
      updateStemRibbon(stemReveal);
      writeEdges(time, stemGustFactor, motionAmp, Math.min(1, revealScale + 0.2));
      writeBridges(time, stemGustFactor, motionAmp);

      renderer.render(scene, camera);
    }

    if (!reduced) { lastMs = performance.now(); raf = requestAnimationFrame(loop); }

    // Deferred collision check + one-shot diagnostics.
    // (a) Scale: the ortho camera maps 1 world unit = 1 screen CSS px
    // (frustum spans 0..innerWidth / 0..innerHeight), so a leaf built at
    // length L should render at exactly L px. Logs actual on-screen
    // attach→tip distance vs constructed length to confirm 1:1 mapping.
    // (b) Construction: reports edges per leaf — the real twin-margin
    // construction yields ~14-17 (midrib + left margin + right margin +
    // 2 veins), NOT 1-3 radiating lines.
    const collisionFrame = requestAnimationFrame(() => {
      if (leaves.length > 0) {
        const leaf = leaves[0];
        const att = leaf.nodes[0].sprite.position;
        // tip = node with the largest rest-relative magnitude (axis*length)
        let tipNode = leaf.nodes[0];
        let tipMag = 0;
        for (const n of leaf.nodes) {
          const m = Math.hypot(n.restRelative.x, n.restRelative.y);
          if (m > tipMag) { tipMag = m; tipNode = n; }
        }
        const screenDist = Math.hypot(tipNode.sprite.position.x - att.x, tipNode.sprite.position.y - att.y);
        console.log(
          `[OliveBranch] diagnostics: constructed length=${leaf.length.toFixed(1)}px, ` +
          `actual screen dist=${screenDist.toFixed(1)}px (1:1 → should match). ` +
          `edges/leaf=${leaf.edges.length} (expect ~14-17; 1-3 = broken placeholder). ` +
          `nodes/leaf=${leaf.nodes.length}. ` +
          `sprays=${SPRAY_ATTACHMENTS.length}, arc=${(SPRAY_ARC / Math.PI).toFixed(2)}π, ` +
          `stemNodes=${stemNodeCount}, leafRange=${LEAF_LENGTH_RANGE}`,
        );
      }
      const pts = allNodes.map((n) => ({ x: n.sprite.position.x, y: n.sprite.position.y }));
      verifyNoCollision(pts);
    });

    // ── Cleanup ─────────────────────────────────────────────────────────
    return () => {
      cancelAnimationFrame(raf);
      cancelAnimationFrame(collisionFrame);
      window.removeEventListener("resize", onResize);
      document.removeEventListener("visibilitychange", onVisibility);
      if (!touch) window.removeEventListener("pointermove", onPointerMove);
      themeObserver.disconnect();
      for (const n of allNodes) { scene.remove(n.sprite); n.material.dispose(); }
      for (const spr of leakSprites) { scene.remove(spr); (spr.material as THREE.SpriteMaterial).dispose(); }
      for (const spr of jointSprites) { scene.remove(spr); (spr.material as THREE.SpriteMaterial).dispose(); }
      for (const l of leaves) {
        if (l.fillMesh) { scene.remove(l.fillMesh); l.fillMesh.geometry.dispose(); }
        if (l.fillMaterial) l.fillMaterial.dispose();
      }
      softTex.dispose();
      edgeGeo.dispose();
      edgeMat.dispose();
      bridgeGeo.dispose();
      bridgeMat.dispose();
      scene.remove(ribbonMesh);
      ribbonGeo.dispose();
      ribbonMat.dispose();
      renderer.dispose();
    };
  }, []);

  return <canvas ref={canvasRef} className="olive-branch" aria-hidden="true" />;
}
