// Hero clearing zone — shared across LivingCanvas (graph) and FogLayer (shader).
// Defines a calm halo around the wordmark + input column where all three systems
// (graph, fog, grain) taper toward zero together, creating a single focal point.
//
// Coordinate space: matches WebGL UV / NDC conventions — origin bottom-left,
// y up. EmptyState sits at marginTop: 38vh, with the wordmark spanning ~38→52vh
// (vUv 0.62→0.48) and the input column extending to ~64vh (vUv 0.36). Center at
// vUv y = 0.50 (= 50% down) places BOTH the wordmark top (dist 0.12) and the
// input bottom (dist 0.14) inside the inner radius (0.16), guaranteeing no graph
// line reaches any letterform — the pass/fail criterion for this pass.

export const CLEARING_CENTER = { x: 0.5, y: 0.50 }; // vUv space (y up)
export const CLEARING_RADIUS_INNER = 0.22; // fully suppressed inside — wide calm zone
export const CLEARING_RADIUS_OUTER = 0.55; // full density resumes beyond — gentle falloff hides edge

// GLSL snippet injected into FogLayer fragment shader. Uses smoothstep so the
// falloff is C1-smooth (no hard ring). Returns ~0 deep in the clearing, ~1
// well outside it.
export const CLEARING_GLSL = /* glsl */ `
uniform vec2 uClearingCenter;
uniform float uClearingInner;
uniform float uClearingOuter;

float clearingFactor(vec2 uv) {
  float dist = distance(uv, uClearingCenter);
  return smoothstep(uClearingInner, uClearingOuter, dist);
}
`;

// JS equivalent for the graph system. Same math, different runtime.
export function clearingFactorJS(uvX: number, uvY: number): number {
  const dx = uvX - CLEARING_CENTER.x;
  const dy = uvY - CLEARING_CENTER.y;
  const dist = Math.sqrt(dx * dx + dy * dy);
  if (dist <= CLEARING_RADIUS_INNER) return 0;
  if (dist >= CLEARING_RADIUS_OUTER) return 1;
  const t = (dist - CLEARING_RADIUS_INNER) / (CLEARING_RADIUS_OUTER - CLEARING_RADIUS_INNER);
  // smoothstep
  const t2 = t * t * (3 - 2 * t);
  return t2;
}

// Convert NDC (camera.project output, x/y in [-1,1], y up) to vUv-style coords
// so the distance check matches the fog shader's vUv space exactly.
export function ndcToUv(ndcX: number, ndcY: number): { x: number; y: number } {
  return { x: (ndcX + 1) * 0.5, y: (ndcY + 1) * 0.5 };
}