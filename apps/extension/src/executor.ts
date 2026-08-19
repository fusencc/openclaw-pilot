import { MAX_PAGE_CHARS, isSafeReadUrl, type ExecutorCommand, type ExecutorResult } from "./protocol";

async function activeTab(): Promise<chrome.tabs.Tab> {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) throw new Error("No active browser tab");
  return tab;
}

async function requireOriginPermission(url: string): Promise<void> {
  const parsed = new URL(url);
  const origin = `${parsed.protocol}//${parsed.host}/*`;
  const allowed = await chrome.permissions.contains({ origins: [origin] });
  if (!allowed) throw new Error(`Origin approval required: ${parsed.host}`);
}

async function sendToActiveTab(type: string): Promise<unknown> {
  const tab = await activeTab();
  return chrome.tabs.sendMessage(tab.id!, { type });
}

export function captureInPage(limit: number) {
  const root = document.querySelector("article,main,[role='main']") ?? document.body;
  const clone = root.cloneNode(true) as HTMLElement;
  clone.querySelectorAll("script,style,noscript,nav,footer,aside,form,button").forEach((node) => node.remove());
  const raw = (clone.innerText || clone.textContent || "").replace(/\s+/g, " ").trim();
  const content = raw.slice(0, limit);
  return {
    title: document.title,
    url: location.href,
    content,
    rawCharCount: raw.length,
    returnedCharCount: content.length,
    isTruncated: raw.length > limit,
  };
}

export function linksInPage() {
  const seen = new Set<string>();
  return Array.from(document.querySelectorAll<HTMLAnchorElement>("a[href]"))
    .map((anchor) => ({
      title: (anchor.innerText || anchor.textContent || "").replace(/\s+/g, " ").trim().slice(0, 200),
      url: anchor.href,
    }))
    .filter((item) => item.title && item.url.startsWith("http") && !seen.has(item.url) && seen.add(item.url))
    .slice(0, 100);
}

async function readFromActiveTab(type: string): Promise<unknown> {
  try {
    return await sendToActiveTab(type);
  } catch {
    const tab = await activeTab();
    const injected = type === "INSIGHTPILOT_CAPTURE"
      ? await chrome.scripting.executeScript({
          target: { tabId: tab.id! },
          func: captureInPage,
          args: [MAX_PAGE_CHARS],
        })
      : await chrome.scripting.executeScript({ target: { tabId: tab.id! }, func: linksInPage });
    return injected[0]?.result;
  }
}

export async function executeCommand(command: ExecutorCommand): Promise<ExecutorResult> {
  try {
    let data: unknown;
    if (command.tool === "search") {
      const engine = command.arguments.engine === "google" ? "google" : "bing";
      const query = encodeURIComponent(String(command.arguments.query ?? ""));
      const url = engine === "google"
        ? `https://www.google.com/search?q=${query}`
        : `https://www.bing.com/search?q=${query}`;
      data = await chrome.tabs.create({ url, active: true });
    } else if (command.tool === "navigate") {
      const url = String(command.arguments.url ?? "");
      if (!isSafeReadUrl(url)) throw new Error("Only HTTP(S) navigation is allowed");
      await requireOriginPermission(url);
      data = await chrome.tabs.create({ url, active: true });
    } else if (command.tool === "scroll") {
      const tab = await activeTab();
      const direction = command.arguments.direction === "up" ? -1 : 1;
      await chrome.scripting.executeScript({
        target: { tabId: tab.id! },
        func: (amount: number) => window.scrollBy({ top: amount * window.innerHeight, behavior: "smooth" }),
        args: [direction],
      });
      data = { direction };
    } else if (command.tool === "capture_page") {
      data = await readFromActiveTab("INSIGHTPILOT_CAPTURE");
    } else if (command.tool === "extract_links") {
      data = await readFromActiveTab("INSIGHTPILOT_LINKS");
    } else {
      data = { finished: true };
    }
    return { id: command.id, taskId: command.taskId, ok: true, data };
  } catch (error) {
    return {
      id: command.id,
      taskId: command.taskId,
      ok: false,
      error: error instanceof Error ? error.message : "Executor command failed",
    };
  }
}
