import { useEffect, useMemo, useState } from "react";

import { ApiClient, type ResearchTask } from "./api";

const DEFAULT_API_URL = "http://127.0.0.1:8000";

export function App() {
  const [apiUrl, setApiUrl] = useState(DEFAULT_API_URL);
  const [objective, setObjective] = useState("");
  const [task, setTask] = useState<ResearchTask | null>(null);
  const [report, setReport] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [lastTaskId, setLastTaskId] = useState("");
  const api = useMemo(() => new ApiClient(apiUrl), [apiUrl]);

  useEffect(() => {
    void chrome.storage.local.get(["apiUrl", "lastTaskId"]).then((stored) => {
      if (typeof stored.apiUrl === "string") setApiUrl(stored.apiUrl);
      if (typeof stored.lastTaskId === "string") setLastTaskId(stored.lastTaskId);
    });
  }, []);

  useEffect(() => {
    if (!lastTaskId || task) return;
    void api.getTask(lastTaskId).then(setTask).catch(() => {
      setLastTaskId("");
      void chrome.storage.local.set({ lastTaskId: "" });
    });
  }, [api, lastTaskId, task]);

  useEffect(() => {
    if (!task || ["completed", "partial", "failed", "cancelled"].includes(task.status)) return;
    const refresh = () => void api.getTask(task.id).then(setTask).catch(showError);
    if (typeof EventSource === "undefined") {
      const timer = setInterval(refresh, 1_500);
      return () => clearInterval(timer);
    }
    const events = new EventSource(api.eventsUrl(task.id));
    const eventNames = ["task.status_changed", "approval.requested", "approval.decided", "source.captured", "report.created"];
    eventNames.forEach((name) => events.addEventListener(name, refresh));
    events.onerror = refresh;
    return () => events.close();
  }, [api, task]);

  function showError(value: unknown) {
    setError(value instanceof Error ? value.message : "请求失败");
  }

  async function createTask() {
    if (!objective.trim()) return;
    try {
      setError("");
      setReport("");
      const created = await api.createTask(objective.trim());
      setTask(created);
      setLastTaskId(created.id);
      await chrome.storage.local.set({ lastTaskId: created.id });
    } catch (value) {
      showError(value);
    }
  }

  async function approve(approvalId: string, approved: boolean) {
    if (!task) return;
    try {
      const approval = task.approvals?.find((item) => item.id === approvalId);
      if (approved && approval) {
        const url = new URL(approval.url);
        const granted = await chrome.permissions.request({
          origins: [`${url.protocol}//${url.host}/*`],
        });
        if (!granted) throw new Error(`未授予 ${approval.domain} 的只读访问权限`);
      }
      setTask(await api.approve(task.id, approvalId, approved));
    } catch (value) {
      showError(value);
    }
  }

  async function loadReport() {
    if (!task) return;
    try {
      setReport((await api.report(task.id)).markdown);
    } catch (value) {
      showError(value);
    }
  }

  async function ask() {
    if (!task || !question.trim()) return;
    try {
      setAnswer((await api.ask(task.id, question.trim())).answer);
    } catch (value) {
      showError(value);
    }
  }

  async function saveApiUrl() {
    await chrome.storage.local.set({ apiUrl });
    location.reload();
  }

  return (
    <main>
      <header>
        <div>
          <span className="eyebrow">CONTROLLED RESEARCH AGENT</span>
          <h1>InsightPilot</h1>
        </div>
        <span className="status-dot" title="本地 API" />
      </header>

      <section className="card">
        <label htmlFor="objective">调研目标</label>
        <textarea
          id="objective"
          value={objective}
          onChange={(event) => setObjective(event.target.value)}
          placeholder="例如：对比三款企业知识库产品的目标用户、定价与核心能力"
        />
        <button onClick={() => void createTask()}>启动受控调研</button>
      </section>

      {task && (
        <section className="card">
          <div className="row"><strong>任务状态</strong><code>{task.status}</code></div>
          <p>{task.objective}</p>
          {task.approvals?.filter((item) => item.status === "pending").map((approval) => (
            <div className="approval" key={approval.id}>
              <div><strong>{approval.domain}</strong><small>{approval.url}</small></div>
              <button className="secondary" onClick={() => void approve(approval.id, false)}>拒绝</button>
              <button onClick={() => void approve(approval.id, true)}>批准</button>
            </div>
          ))}
          <div className="actions">
            <button className="secondary" onClick={() => void api.cancel(task.id).then(setTask).catch(showError)}>取消</button>
            <button disabled={!['completed', 'partial'].includes(task.status)} onClick={() => void loadReport()}>查看报告</button>
          </div>
        </section>
      )}

      {report && <section className="card report"><pre>{report}</pre></section>}
      {task && ['completed', 'partial'].includes(task.status) && (
        <section className="card">
          <label htmlFor="question">基于已采集资料追问</label>
          <input id="question" value={question} onChange={(event) => setQuestion(event.target.value)} />
          <button onClick={() => void ask()}>提问</button>
          {answer && <p className="answer">{answer}</p>}
        </section>
      )}

      <details>
        <summary>连接设置</summary>
        <input value={apiUrl} onChange={(event) => setApiUrl(event.target.value)} />
        <button className="secondary" onClick={() => void saveApiUrl()}>保存并重连</button>
      </details>
      {error && <div className="error">{error}</div>}
    </main>
  );
}
