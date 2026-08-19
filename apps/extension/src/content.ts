import { MAX_PAGE_CHARS, type CapturedPage } from "./protocol";

function visibleText(element: Element): string {
  const clone = element.cloneNode(true) as HTMLElement;
  clone.querySelectorAll("script,style,noscript,nav,footer,aside,form,button").forEach((node) => node.remove());
  return (clone.innerText || clone.textContent || "").replace(/\s+/g, " ").trim();
}

export function captureCurrentPage(): CapturedPage {
  const root = document.querySelector("article, main, [role='main']") ?? document.body;
  const raw = visibleText(root);
  const content = raw.slice(0, MAX_PAGE_CHARS);
  return {
    title: document.title,
    url: location.href,
    content,
    rawCharCount: raw.length,
    returnedCharCount: content.length,
    isTruncated: raw.length > MAX_PAGE_CHARS,
  };
}

export function extractPageLinks(): Array<{ title: string; url: string }> {
  const seen = new Set<string>();
  const links: Array<{ title: string; url: string }> = [];
  document.querySelectorAll<HTMLAnchorElement>("a[href]").forEach((anchor) => {
    const title = (anchor.innerText || anchor.textContent || "").replace(/\s+/g, " ").trim();
    if (!title || !anchor.href.startsWith("http") || seen.has(anchor.href)) return;
    seen.add(anchor.href);
    links.push({ title: title.slice(0, 200), url: anchor.href });
  });
  return links.slice(0, 100);
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === "INSIGHTPILOT_CAPTURE") sendResponse(captureCurrentPage());
  if (message?.type === "INSIGHTPILOT_LINKS") sendResponse(extractPageLinks());
  return false;
});
