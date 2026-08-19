import { describe, expect, it } from "vitest";

import { isSafeReadUrl } from "./protocol";

describe("isSafeReadUrl", () => {
  it.each(["https://example.com", "http://example.com/a"])("allows %s", (url) => {
    expect(isSafeReadUrl(url)).toBe(true);
  });

  it.each(["javascript:alert(1)", "file:///etc/passwd", "not-a-url"])("rejects %s", (url) => {
    expect(isSafeReadUrl(url)).toBe(false);
  });
});
