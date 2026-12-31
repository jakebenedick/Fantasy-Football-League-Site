import { afterEach, describe, expect, it, vi } from "vitest";
import { getJson } from "./apiClient";

afterEach(() => vi.unstubAllGlobals());

describe("getJson", () => {
  it("coalesces overlapping reads but fetches again after completion", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ ok: true })));
    vi.stubGlobal("fetch", fetchMock);
    const first = getJson<{ ok: boolean }>("/same");
    const second = getJson<{ ok: boolean }>("/same");
    expect(first).toBe(second);
    expect(await second).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    await getJson("/same");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("isolates paths and releases failed requests for retry", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: "busy" }), { status: 503 }))
      .mockImplementation(async () => new Response(JSON.stringify({ ok: true })));
    vi.stubGlobal("fetch", fetchMock);
    const failed = getJson("/league/a");
    expect(getJson("/league/a")).toBe(failed);
    const other = getJson("/league/b");
    await expect(failed).rejects.toThrow("busy");
    await expect(other).resolves.toEqual({ ok: true });
    await expect(getJson("/league/a")).resolves.toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });
});
