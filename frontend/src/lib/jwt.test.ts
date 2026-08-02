import { describe, expect, it } from "vitest";
import { decodeJwtSub } from "../lib/jwt";

describe("decodeJwtSub", () => {
  it("reads sub from a JWT payload", () => {
    const header = btoa(JSON.stringify({ alg: "none", typ: "JWT" }))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
    const payload = btoa(JSON.stringify({ sub: "engineering_user" }))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
    expect(decodeJwtSub(`${header}.${payload}.sig`)).toBe("engineering_user");
  });

  it("returns null for garbage", () => {
    expect(decodeJwtSub("not-a-jwt")).toBeNull();
  });
});
