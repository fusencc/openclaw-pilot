import { executeCommand } from "./executor";
import type { ExecutorCommand } from "./protocol";

const DEFAULT_API_URL = "http://127.0.0.1:8000";
let socket: WebSocket | null = null;
let reconnectTimer: number | undefined;

async function apiUrl(): Promise<string> {
  const stored = await chrome.storage.local.get("apiUrl");
  return typeof stored.apiUrl === "string" && stored.apiUrl ? stored.apiUrl : DEFAULT_API_URL;
}

async function connectExecutor(): Promise<void> {
  if (socket?.readyState === WebSocket.OPEN || socket?.readyState === WebSocket.CONNECTING) return;
  const base = await apiUrl();
  const url = new URL("/api/v1/executors/extension", base);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  socket = new WebSocket(url);
  socket.onopen = () => socket?.send(JSON.stringify({ type: "hello", executor: "extension" }));
  socket.onmessage = async (event) => {
    const command = JSON.parse(String(event.data)) as ExecutorCommand;
    const result = await executeCommand(command);
    socket?.send(JSON.stringify({ type: "result", ...result }));
  };
  socket.onclose = scheduleReconnect;
  socket.onerror = () => socket?.close();
}

function scheduleReconnect(): void {
  socket = null;
  if (reconnectTimer) clearTimeout(reconnectTimer);
  reconnectTimer = setTimeout(() => void connectExecutor(), 2_000) as unknown as number;
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
  void connectExecutor();
});
chrome.runtime.onStartup.addListener(() => void connectExecutor());
void connectExecutor();
