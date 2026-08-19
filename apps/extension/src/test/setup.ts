import { vi } from "vitest";

const storage = new Map<string, unknown>();

Object.defineProperty(globalThis, "chrome", {
  configurable: true,
  value: {
    runtime: {
      onMessage: { addListener: vi.fn() },
      onInstalled: { addListener: vi.fn() },
      onStartup: { addListener: vi.fn() },
    },
    storage: {
      local: {
        get: vi.fn(async (keys: string | string[]) => {
          const requested = Array.isArray(keys) ? keys : [keys];
          return Object.fromEntries(requested.map((key) => [key, storage.get(key)]));
        }),
        set: vi.fn(async (values: Record<string, unknown>) => {
          Object.entries(values).forEach(([key, value]) => storage.set(key, value));
        }),
        clear: vi.fn(async () => storage.clear()),
      },
    },
    tabs: {
      query: vi.fn(async () => [{ id: 7, url: "https://example.com" }]),
      create: vi.fn(async (options: object) => ({ id: 8, ...options })),
      sendMessage: vi.fn(async () => ({})),
    },
    permissions: {
      contains: vi.fn(async () => true),
      request: vi.fn(async () => true),
    },
    scripting: { executeScript: vi.fn(async () => []) },
    sidePanel: { setPanelBehavior: vi.fn(async () => undefined) },
  },
});
