import type { ManifestV3Export } from "@crxjs/vite-plugin";

const manifest: ManifestV3Export = {
  manifest_version: 3,
  name: "InsightPilot",
  description: "受控企业网页调研 Agent：搜索、审批、采集、证据报告与问答。",
  version: "2.0.0",
  action: { default_title: "Open InsightPilot" },
  background: { service_worker: "src/background.ts", type: "module" },
  side_panel: { default_path: "src/sidepanel.html" },
  permissions: ["storage", "tabs", "activeTab", "scripting", "sidePanel"],
  host_permissions: [
    "https://www.google.com/*",
    "https://www.google.com.hk/*",
    "https://www.bing.com/*",
    "http://127.0.0.1:8000/*",
    "http://localhost:8000/*"
  ],
  optional_host_permissions: ["https://*/*", "http://*/*"],
  content_scripts: [
    {
      matches: ["https://www.google.com/*", "https://www.google.com.hk/*", "https://www.bing.com/*"],
      js: ["src/content.ts"],
      run_at: "document_idle"
    }
  ],
  icons: {
    "16": "icons/icon16.png",
    "32": "icons/icon32.png",
    "48": "icons/icon48.png",
    "128": "icons/icon128.png"
  },
  web_accessible_resources: []
};

export default manifest;
