import { expect, test, chromium } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

test("MV3 extension loads its side panel in a persistent context", async () => {
  const extensionPath = path.resolve(
    path.dirname(fileURLToPath(import.meta.url)),
    "../dist",
  );
  const context = await chromium.launchPersistentContext("", {
    channel: "chromium",
    headless: true,
    args: [
      `--disable-extensions-except=${extensionPath}`,
      `--load-extension=${extensionPath}`,
    ],
  });

  try {
    let worker = context.serviceWorkers()[0];
    worker ??= await context.waitForEvent("serviceworker");
    const extensionId = new URL(worker.url()).host;
    const panel = await context.newPage();
    await panel.goto(`chrome-extension://${extensionId}/src/sidepanel.html`);

    await expect(panel.getByRole("heading", { name: "InsightPilot" })).toBeVisible();
    await expect(panel.getByRole("button", { name: "启动受控调研" })).toBeVisible();
  } finally {
    await context.close();
  }
});
