import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError, getToken, setUnauthorizedHandler } from "./api";

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn().mockResolvedValue(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client", () => {
  it("stores the token on login and sends it on later calls", async () => {
    mockFetch(200, { access_token: "abc", user: { id: 1, name: "Alice" } });
    await api.login("alice@example.com", "demo");
    expect(getToken()).toBe("abc");

    const fetchFn = mockFetch(200, []);
    await api.datasets();
    const headers = fetchFn.mock.calls[0]![1].headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer abc");
  });

  it("surfaces the server's error message", async () => {
    mockFetch(409, { detail: "Request is already approved" });
    await expect(api.decide(1, "approve", "")).rejects.toMatchObject({
      status: 409,
      message: "Request is already approved",
    });
  });

  it("reads FastAPI validation errors", async () => {
    mockFetch(422, { detail: [{ msg: "Input should be greater than or equal to 1" }] });
    const err = await api.createRequest({
      dataset_id: 1,
      access_level: "read",
      purpose: "x",
      duration_days: 0,
    }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).message).toMatch(/greater than or equal/);
  });

  it("clears the session and notifies the app on 401", async () => {
    sessionStorage.setItem("acp.token", "expired");
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    mockFetch(401, { detail: "Not authenticated" });
    await expect(api.me()).rejects.toBeInstanceOf(ApiError);
    expect(getToken()).toBeNull();
    expect(handler).toHaveBeenCalledOnce();
  });
});
