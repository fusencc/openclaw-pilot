import { beforeEach, describe, expect, it } from "vitest";

import { captureCurrentPage, extractPageLinks } from "./content";

function setBody(markup: string) {
  const parsed = new DOMParser().parseFromString(markup, "text/html");
  document.body.replaceChildren(...parsed.body.childNodes);
}

describe("page capture", () => {
  beforeEach(() => {
    document.title = "Research source";
    document.body.replaceChildren();
  });

  it("prefers article text and removes navigation noise", () => {
    setBody(`
      <nav>Ignore me</nav>
      <article><h1>Product A</h1><p>${"Evidence sentence. ".repeat(20)}</p><button>Buy</button></article>
    `);
    const result = captureCurrentPage();
    expect(result.title).toBe("Research source");
    expect(result.content).toContain("Product A");
    expect(result.content).not.toContain("Buy");
    expect(result.isTruncated).toBe(false);
  });

  it("deduplicates links and ignores empty or unsafe anchors", () => {
    setBody(`
      <a href="https://example.com/a">Source A</a>
      <a href="https://example.com/a">Duplicate</a>
      <a href="javascript:void(0)">Unsafe</a>
      <a href="https://example.com/empty"></a>
    `);
    expect(extractPageLinks()).toEqual([{ title: "Source A", url: "https://example.com/a" }]);
  });
});
