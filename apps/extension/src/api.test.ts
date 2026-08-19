import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClient } from "./api";

describe("ApiClient", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("creates a bounded dual-engine research task", async () => {
    const fetchMock = vi.fn(
      async (_input: RequestInfo | URL, _init?: RequestInit) =>
        new Response(JSON.stringify({ id: "t1" }), { status: 201 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    await new ApiClient("http://api.test").createTask("compare enterprise products");
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://api.test/api/v1/tasks");
    expect(JSON.parse(String(init?.body))).toMatchObject({
      search_engines: ["google", "bing"],
      max_pages: 5,
      executor: "extension",
    });
  });

  it("surfaces HTTP failures without hiding the response", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("task missing", { status: 404 })));
    await expect(new ApiClient("http://api.test").getTask("missing")).rejects.toThrow("task missing");
  });

  it("maps approval, cancellation, report and question endpoints", async () => {
    const fetchMock = vi.fn(
      async (_input: RequestInfo | URL, _init?: RequestInit) =>
        new Response(JSON.stringify({ ok: true }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const client = new ApiClient("http://api.test");
    await client.approve("t1", "a1", true);
    await client.cancel("t1");
    await client.report("t1");
    await client.ask("t1", "What differs?");
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "http://api.test/api/v1/tasks/t1/approvals/a1",
      "http://api.test/api/v1/tasks/t1/cancel",
      "http://api.test/api/v1/tasks/t1/report",
      "http://api.test/api/v1/tasks/t1/questions",
    ]);
  });
});
