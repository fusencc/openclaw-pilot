export type ExecutorTool =
  | "search"
  | "navigate"
  | "scroll"
  | "capture_page"
  | "extract_links"
  | "finish_research";

export interface ExecutorCommand {
  id: string;
  taskId: string;
  tool: ExecutorTool;
  arguments: Record<string, unknown>;
}

export interface ExecutorResult {
  id: string;
  taskId: string;
  ok: boolean;
  data?: unknown;
  error?: string;
}

export interface CapturedPage {
  title: string;
  url: string;
  content: string;
  rawCharCount: number;
  returnedCharCount: number;
  isTruncated: boolean;
}

export const MAX_PAGE_CHARS = 100_000;

export function isSafeReadUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:";
  } catch {
    return false;
  }
}
