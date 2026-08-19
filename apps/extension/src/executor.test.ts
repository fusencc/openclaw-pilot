import { beforeEach, describe, expect, it, vi } from "vitest";

import { captureInPage, executeCommand, linksInPage } from "./executor";

describe("extension executor", () => {
  beforeEach(() => vi.clearAllMocks());

  it("opens a Google search without exposing write actions", async () => {
    const result = await executeCommand({
      id: "c1",
      taskId: "t1",
      tool: "search",
      arguments: { engine: "google", query: "AI knowledge base" },
    });
    expect(result.ok).toBe(true);
    expect(chrome.tabs.create).toHaveBeenCalledWith({
      url: "https://www.google.com/search?q=AI%20knowledge%20base",
      active: true,
    });
  });

  it("rejects non-HTTP navigation before touching Chrome", async () => {
    const result = await executeCommand({
      id: "c2",
      taskId: "t1",
      tool: "navigate",
      arguments: { url: "file:///etc/passwd" },
    });
    expect(result.ok).toBe(false);
    expect(result.error).toContain("HTTP(S)");
  });

  it("requires origin permission for approved navigation", async () => {
    vi.mocked(chrome.permissions.contains).mockResolvedValueOnce(false as never);
    const result = await executeCommand({
      id: "c3",
      taskId: "t1",
      tool: "navigate",
      arguments: { url: "https://vendor.example/pricing" },
    });
    expect(result.ok).toBe(false);
    expect(result.error).toContain("Origin approval required");
  });

  it("captures, extracts links, scrolls and finishes through read-only tools", async () => {
    vi.mocked(chrome.tabs.sendMessage)
      .mockResolvedValueOnce({ title: "Page" } as never)
      .mockResolvedValueOnce([{ title: "Link", url: "https://example.com" }] as never);
    const base = { taskId: "t1", arguments: {} };
    expect((await executeCommand({ id: "1", tool: "capture_page", ...base })).ok).toBe(true);
    expect((await executeCommand({ id: "2", tool: "extract_links", ...base })).ok).toBe(true);
    expect(
      (await executeCommand({ id: "3", tool: "scroll", taskId: "t1", arguments: { direction: "down" } })).ok,
    ).toBe(true);
    expect((await executeCommand({ id: "4", tool: "finish_research", ...base })).ok).toBe(true);
  });

  it("injects a read-only extractor when an approved page has no content script", async () => {
    vi.mocked(chrome.tabs.sendMessage).mockRejectedValueOnce(new Error("Receiving end missing"));
    vi.mocked(chrome.scripting.executeScript).mockResolvedValueOnce([
      { frameId: 0, result: { title: "Approved page", content: "Evidence" } },
    ] as never);
    const result = await executeCommand({
      id: "5",
      taskId: "t1",
      tool: "capture_page",
      arguments: {},
    });
    expect(result.ok).toBe(true);
    expect(result.data).toMatchObject({ title: "Approved page" });
  });

  it("extracts cleaned evidence and unique HTTP links in an injected page", () => {
    document.title = "Evidence page";
    const parsed = new DOMParser().parseFromString(`
      <main><nav>Noise</nav><p>Enterprise evidence</p></main>
      <a href="https://vendor.example/a">Vendor</a>
      <a href="https://vendor.example/a">Duplicate</a>
      <a href="mailto:test@example.com">Mail</a>
    `, "text/html");
    document.body.replaceChildren(...parsed.body.childNodes);
    expect(captureInPage(10)).toMatchObject({
      title: "Evidence page",
      content: "Enterprise",
      isTruncated: true,
    });
    expect(linksInPage()).toEqual([{ title: "Vendor", url: "https://vendor.example/a" }]);
  });
});
