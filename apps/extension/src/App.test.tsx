import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";

const completedTask = {
  id: "task-1",
  objective: "Compare enterprise knowledge products",
  status: "completed",
  search_engines: ["google", "bing"],
  max_pages: 5,
  executor: "extension",
  approvals: [],
};

describe("InsightPilot side panel", () => {
  afterEach(() => {
    cleanup();
    void chrome.storage.local.clear();
    vi.unstubAllGlobals();
  });

  it("creates a task, loads its report and asks an evidence question", async () => {
    const fetchMock = vi.fn(async (url: string) => {
      if (url.endsWith("/report")) {
        return new Response(JSON.stringify({ markdown: "# Evidence report" }), { status: 200 });
      }
      if (url.endsWith("/questions")) {
        return new Response(JSON.stringify({ answer: "Evidence-backed answer [source-1]" }), {
          status: 200,
        });
      }
      return new Response(JSON.stringify(completedTask), { status: 201 });
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);

    fireEvent.change(screen.getByLabelText("调研目标"), {
      target: { value: completedTask.objective },
    });
    fireEvent.click(screen.getByText("启动受控调研"));
    expect(await screen.findByText(completedTask.objective)).toBeTruthy();
    expect(screen.getByText("completed")).toBeTruthy();

    fireEvent.click(screen.getByText("查看报告"));
    expect(await screen.findByText("# Evidence report")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("基于已采集资料追问"), {
      target: { value: "What is different?" },
    });
    fireEvent.click(screen.getByText("提问"));
    expect(await screen.findByText("Evidence-backed answer [source-1]")).toBeTruthy();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3));
  });

  it("shows API errors and saves a changed endpoint", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("backend offline", { status: 503 })));
    render(<App />);
    fireEvent.change(screen.getByLabelText("调研目标"), { target: { value: "A valid task objective" } });
    fireEvent.click(screen.getByText("启动受控调研"));
    expect(await screen.findByText("backend offline")).toBeTruthy();

    fireEvent.click(screen.getByText("连接设置"));
    const endpoint = screen.getByDisplayValue("http://127.0.0.1:8000");
    fireEvent.change(endpoint, { target: { value: "http://localhost:9000" } });
    expect(screen.getByText("保存并重连")).toBeTruthy();
  });
});
