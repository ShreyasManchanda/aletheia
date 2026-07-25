import { useEffect, useRef } from "react";
import * as THREE from "three";
import { prefersReducedMotion } from "../lib/gsap";
import { CLEARING_CENTER, CLEARING_RADIUS_INNER, CLEARING_RADIUS_OUTER, CLEARING_GLSL } from "../lib/clearing";

// ── Ashima Arts Simplex Noise GLSL (public domain) ────────────────────
const SIMPLEX_NOISE_GLSL = /* glsl */ `
vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
vec4 permute(vec4 x) { return mod289(((x * 34.0) + 10.0) * x); }
vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }
float snoise(vec3 v) {
  const vec2 C = vec2(1.0 / 6.0, 1.0 / 3.0);
  const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
  vec3 i  = floor(v + dot(v, C.yyy));
  vec3 x0 = v - i + dot(i, C.xxx);
  vec3 g  = step(x0.yzx, x0.xyz);
  vec3 l  = 1.0 - g;
  vec3 i1 = min(g.xyz, l.zxy);
  vec3 i2 = max(g.xyz, l.zxy);
  vec3 x1 = x0 - i1 + C.xxx;
  vec3 x2 = x0 - i2 + C.yyy;
  vec3 x3 = x0 - D.yyy;
  i = mod289(i);
  vec4 p = permute(permute(permute(
    i.z + vec4(0.0, i1.z, i2.z, 1.0))
    + i.y + vec4(0.0, i1.y, i2.y, 1.0))
    + i.x + vec4(0.0, i1.x, i2.x, 1.0));
  float n_ = 0.142857142857;
  vec3 ns = n_ * D.wyz - D.xzx;
  vec4 j  = p - 49.0 * floor(p * ns.z * ns.z);
  vec4 x_ = floor(j * ns.z);
  vec4 y_ = floor(j - 7.0 * x_);
  vec4 x  = x_ * ns.x + ns.yyyy;
  vec4 y  = y_ * ns.x + ns.yyyy;
  vec4 h  = 1.0 - abs(x) - abs(y);
  vec4 b0 = vec4(x.xy, y.xy);
  vec4 b1 = vec4(x.zw, y.zw);
  vec4 s0 = floor(b0) * 2.0 + 1.0;
  vec4 s1 = floor(b1) * 2.0 + 1.0;
  vec4 sh = -step(h, vec4(0.0));
  vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
  vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
  vec3 p0 = vec3(a0.xy, h.x);
  vec3 p1 = vec3(a0.zw, h.y);
  vec3 p2 = vec3(a1.xy, h.z);
  vec3 p3 = vec3(a1.zw, h.w);
  vec4 norm = taylorInvSqrt(vec4(dot(p0,p0), dot(p1,p1), dot(p2,p2), dot(p3,p3)));
  p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
  vec4 m = max(0.5 - vec4(dot(x0,x0), dot(x1,x1), dot(x2,x2), dot(x3,x3)), 0.0);
  m = m * m;
  return 105.0 * dot(m * m, vec4(dot(p0,x0), dot(p1,x1), dot(p2,x2), dot(p3,x3)));
}
`;

// ── Film grain GLSL (sin-free hash, resolution-independent) ────────────
const GRAIN_GLSL = /* glsl */ `
float hash(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}

float grain(vec2 uv, float time) {
  vec2 offsetUv = uv + vec2(time * 0.7, time * 0.3);
  float grainDensity = 400.0;
  return hash(offsetUv * grainDensity);
}
`;

// ── Shaders ────────────────────────────────────────────────────────────
const vertexShader = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

const fragmentShader = /* glsl */ `
precision highp float;

uniform float uTime;
uniform vec3 uColorTop;
uniform vec3 uColorMid;
uniform vec3 uColorBottom;
varying vec2 vUv;

${SIMPLEX_NOISE_GLSL}
${GRAIN_GLSL}

${CLEARING_GLSL}

void main() {
  vec2 uv = vUv;

  // Directional base gradient — "light source" structure independent of noise.
  // Horizon sits at ~72% down the viewport so the upper portion stays cleaner.
  float gradPos = uv.y;
  vec3 baseColor;
  if (gradPos > 0.72) {
    baseColor = mix(uColorMid, uColorTop, smoothstep(0.72, 1.0, gradPos));
  } else {
    baseColor = mix(uColorBottom, uColorMid, smoothstep(0.0, 0.72, gradPos));
  }

  // Noise distorts the gradient boundary — organic drift without losing
  // the directional "light" structure.
  float n1 = snoise(vec3(uv * 1.2, uTime * 0.015));
  float distortedY = uv.y + n1 * 0.12;

  float n2 = snoise(vec3(uv * 2.5 + 50.0, uTime * 0.02));
  float fogAlpha = smoothstep(0.1, 0.7, distortedY + n2 * 0.15) * 0.08;

  // Grain concentrated at gradient transitions — dithering work where
  // banding is most visible, with a raised baseline so grain reads as
  // present everywhere, not just at transition bands.
  float transitionProximity = 1.0 - abs(fract(distortedY * 3.0) - 0.5) * 2.0;
  float g = grain(vUv, uTime) - 0.5;
  float grainStrength = mix(0.06, 0.12, transitionProximity);

  // Hero clearing — graph, fog, and grain all quiet together behind the
  // wordmark + input column. Tapers emissive intensity across the clearing
  // zone rather than just alpha, so the calm reads as a calm region, not a
  // distinct shape.
  float cf = clearingFactor(uv);

  // Hero clearing — fog is the opaque background, so the calm zone isn't made
  // transparent; it's flattened toward the warm mid tone, with grain tapered.
  // Graph + fog + grain all quiet together here.
  vec3 calmColor = uColorMid; // calm = flat warm mid, no cool note, no grain
  baseColor = mix(calmColor, baseColor, cf);
  grainStrength *= cf;

  vec3 color = baseColor + g * grainStrength;

  gl_FragColor = vec4(color, 1.0);
}
`;

// ── CSS var → THREE.Color ──────────────────────────────────────────────
function readColorVar(name: string, fallback: string): THREE.Color {
  if (typeof document === "undefined") return new THREE.Color(fallback);
  const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return new THREE.Color(raw || fallback);
}

// ── Component ──────────────────────────────────────────────────────────
export function FogLayer({ intensity = 1.0 }: { intensity?: number }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const intensityRef = useRef(intensity);

  // Tween canvas opacity to match intensity prop with CSS transition
  useEffect(() => {
    intensityRef.current = intensity;
    const el = canvasRef.current;
    if (el) {
      el.style.transition = "opacity 0.4s var(--ease-out)";
      el.style.opacity = String(intensity);
    }
  }, [intensity]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const reduced = prefersReducedMotion();

    // Renderer
    const renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: true,
      antialias: false,
      powerPreference: "low-power",
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setClearColor(0x000000, 0);

    // Scene + ortho camera (screen-space quad)
    const scene = new THREE.Scene();
    const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

    // Fullscreen quad
    const geo = new THREE.PlaneGeometry(2, 2);

    const mat = new THREE.ShaderMaterial({
      vertexShader,
      fragmentShader,
      transparent: true,
      depthWrite: false,
      precision: "highp",
      uniforms: {
        uTime: { value: 0 },
        uColorTop: { value: readColorVar("--fog-top", "#0A0908") },
        uColorMid: { value: readColorVar("--fog-mid", "#2A1F14") },
        uColorBottom: { value: readColorVar("--fog-bottom", "#14121A") },
        uClearingCenter: { value: new THREE.Vector2(CLEARING_CENTER.x, CLEARING_CENTER.y) },
        uClearingInner: { value: CLEARING_RADIUS_INNER },
        uClearingOuter: { value: CLEARING_RADIUS_OUTER },
      },
    });

    scene.add(new THREE.Mesh(geo, mat));

    // Theme toggle → update fog colors
    const refreshColors = () => {
      mat.uniforms.uColorTop.value = readColorVar("--fog-top", "#0A0908");
      mat.uniforms.uColorMid.value = readColorVar("--fog-mid", "#2A1F14");
      mat.uniforms.uColorBottom.value = readColorVar("--fog-bottom", "#14121A");
      if (reduced) renderer.render(scene, camera);
    };
    const themeObserver = new MutationObserver(refreshColors);
    themeObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });

    // Resize
    const onResize = () => {
      renderer.setSize(window.innerWidth, window.innerHeight);
    };
    window.addEventListener("resize", onResize);

    // Visibility pause
    let tabHidden = false;
    const onVisibility = () => {
      tabHidden = document.hidden;
      if (!tabHidden && !reduced) {
        clock.getDelta(); // clear accumulated delta so next frame doesn't jump
        raf = requestAnimationFrame(loop);
      }
    };
    document.addEventListener("visibilitychange", onVisibility);

    // Static frame for reduced-motion
    if (reduced) {
      renderer.render(scene, camera);
    }

    // Render loop
    let raf = 0;
    const clock = new THREE.Clock();

    function loop() {
      if (reduced || tabHidden) return;
      raf = requestAnimationFrame(loop);

      const delta = clock.getDelta();
      mat.uniforms.uTime.value += delta * 1.0;

      renderer.render(scene, camera);
    }

    if (!reduced) {
      clock.start();
      raf = requestAnimationFrame(loop);
    }

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", onResize);
      document.removeEventListener("visibilitychange", onVisibility);
      themeObserver.disconnect();
      geo.dispose();
      mat.dispose();
      renderer.dispose();
    };
  }, []);

  return <canvas ref={canvasRef} className="fog-layer" aria-hidden="true" />;
}
