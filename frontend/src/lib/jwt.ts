import { hmacSha256HexSync } from "./hmac-sha256-sync";

const enc = new TextEncoder();

function base64Url(bytes: Uint8Array): string {
  let s = "";
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function base64UrlStr(s: string): string {
  return base64Url(enc.encode(s));
}

function signHs256(data: string, secret: string): string {
  const hex = hmacSha256HexSync(data, secret);
  const bytes = new Uint8Array(hex.length / 2);
  for (let i = 0; i < bytes.length; i++) {
    bytes[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return base64Url(bytes);
}

/** Mint an HS256 JWT with `{ sub }` claim. Demo mode only — never shipped in production. */
export function mintDemoJwt(sub: string): string {
  if (import.meta.env.PROD) {
    throw new Error("Demo JWT minting is disabled in production builds");
  }
  if (import.meta.env.VITE_DEMO_MODE !== "true") {
    throw new Error("Demo JWT minting requires VITE_DEMO_MODE=true");
  }
  if (!import.meta.env.VITE_JWT_SECRET) {
    throw new Error("VITE_JWT_SECRET not set");
  }
  const header = { alg: "HS256", typ: "JWT" };
  const payload = { sub };
  const headerB64 = base64UrlStr(JSON.stringify(header));
  const payloadB64 = base64UrlStr(JSON.stringify(payload));
  const data = `${headerB64}.${payloadB64}`;
  return `${data}.${signHs256(data, import.meta.env.VITE_JWT_SECRET)}`;
}

export function decodeJwtSub(token: string): string | null {
  try {
    const parts = token.split(".");
    if (parts.length < 2) return null;
    const payload = JSON.parse(atob(parts[1].replace(/-/g, "+").replace(/_/g, "/")));
    return (payload.sub as string) ?? null;
  } catch {
    return null;
  }
}