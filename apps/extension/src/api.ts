export type TaskStatus =
  | "created"
  | "planning"
  | "awaiting_approval"
  | "running"
  | "synthesizing"
  | "completed"
  | "partial"
  | "failed"
  | "cancelled";

export interface ResearchTask {
  id: string;
  objective: string;
  status: TaskStatus;
  search_engines: string[];
  max_pages: number;
  executor: string;
  error?: string | null;
  approvals?: Array<{ id: string; domain: string; status: string; url: string }>;
}

export class ApiClient {
  constructor(private readonly baseUrl: string) {}

  eventsUrl(taskId: string): string {
    return `${this.baseUrl}/api/v1/tasks/${taskId}/events`;
  }

  async createTask(objective: string): Promise<ResearchTask> {
    return this.request("/api/v1/tasks", {
      method: "POST",
      body: JSON.stringify({
        objective,
        search_engines: ["google", "bing"],
        max_pages: 5,
        executor: "extension",
      }),
    });
  }

  getTask(id: string): Promise<ResearchTask> {
    return this.request(`/api/v1/tasks/${id}`);
  }

  approve(taskId: string, approvalId: string, approved: boolean): Promise<ResearchTask> {
    return this.request(`/api/v1/tasks/${taskId}/approvals/${approvalId}`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    });
  }

  cancel(taskId: string): Promise<ResearchTask> {
    return this.request(`/api/v1/tasks/${taskId}/cancel`, { method: "POST" });
  }

  async report(taskId: string): Promise<{ markdown: string }> {
    return this.request(`/api/v1/tasks/${taskId}/report`);
  }

  async ask(taskId: string, question: string): Promise<{ answer: string }> {
    return this.request(`/api/v1/tasks/${taskId}/questions`, {
      method: "POST",
      body: JSON.stringify({ question }),
    });
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers: { "content-type": "application/json", ...init.headers },
    });
    if (!response.ok) throw new Error((await response.text()) || `HTTP ${response.status}`);
    return response.json() as Promise<T>;
  }
}
