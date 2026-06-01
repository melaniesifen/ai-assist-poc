import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8787";

type DocumentContext = {
  documentId: string;
  title: string;
  revisionId: string | null;
  text: string;
  contentBytes: number;
};

type Action = {
  action_id: string;
  status: string;
  document_title: string;
  target_text: string;
  replacement_text: string;
  summary: string;
  rationale: string;
  conflict_code: string | null;
};

function App() {
  const [googleConnected, setGoogleConnected] = useState(false);
  const [documentId, setDocumentId] = useState("");
  const [instruction, setInstruction] = useState("Improve the clarity of the most important sentence.");
  const [doc, setDoc] = useState<DocumentContext | null>(null);
  const [action, setAction] = useState<Action | null>(null);
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState<string[]>([]);

  useEffect(() => {
    void refreshStatus();
  }, []);

  const preview = useMemo(() => {
    if (!doc) return "";
    return doc.text.length > 4000 ? `${doc.text.slice(0, 4000)}\n...` : doc.text;
  }, [doc]);

  async function refreshStatus() {
    const response = await fetch(`${API_BASE}/auth/google/status`);
    const data = await response.json();
    setGoogleConnected(Boolean(data.connected));
  }

  async function connectGoogle() {
    const response = await fetch(`${API_BASE}/auth/google/start`);
    const data = await response.json();
    if (data.authUrl) window.location.href = data.authUrl;
  }

  async function readDocument() {
    await run("Read Google Doc", async () => {
      const data = await post("/documents/read", { documentId });
      setDoc(data);
      setAction(null);
    });
  }

  async function propose() {
    await run("Create proposal", async () => {
      const data = await post("/assistant/propose", { documentId, instruction });
      setDoc(data.document);
      setAction(data.action);
    });
  }

  async function approve() {
    if (!action) return;
    await run("Approve action", async () => {
      const data = await post(`/actions/${action.action_id}/approve`, {});
      setAction(data.action);
    });
  }

  async function reject() {
    if (!action) return;
    await run("Reject action", async () => {
      const data = await post(`/actions/${action.action_id}/reject`, {});
      setAction(data.action);
    });
  }

  async function apply() {
    if (!action) return;
    await run("Apply action", async () => {
      const data = await post(`/actions/${action.action_id}/apply`, {
        idempotencyKey: crypto.randomUUID()
      });
      setAction(data.action);
    });
  }

  async function run(label: string, task: () => Promise<void>) {
    setBusy(true);
    append(`${label}: started`);
    try {
      await task();
      append(`${label}: ok`);
    } catch (error) {
      append(`${label}: ${error instanceof Error ? error.message : "failed"}`);
    } finally {
      setBusy(false);
    }
  }

  function append(message: string) {
    setLog((current) => [`${new Date().toLocaleTimeString()} ${message}`, ...current].slice(0, 12));
  }

  return (
    <main className="shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Local POC</p>
          <h1>AI Assist Google Docs Loop</h1>
        </div>
        <button onClick={connectGoogle} disabled={googleConnected || busy}>
          {googleConnected ? "Google connected" : "Connect Google"}
        </button>
      </header>

      <section className="grid">
        <section className="panel controls">
          <label>
            Google Doc ID
            <input value={documentId} onChange={(event) => setDocumentId(event.target.value)} />
          </label>
          <label>
            Instruction
            <textarea value={instruction} onChange={(event) => setInstruction(event.target.value)} rows={5} />
          </label>
          <div className="button-row">
            <button onClick={readDocument} disabled={!googleConnected || !documentId || busy}>Read</button>
            <button className="primary" onClick={propose} disabled={!googleConnected || !documentId || !instruction || busy}>
              Propose
            </button>
          </div>
        </section>

        <section className="panel document">
          <div className="panel-title">
            <h2>{doc?.title ?? "Document"}</h2>
            {doc && <span>{doc.contentBytes} bytes</span>}
          </div>
          <pre>{preview || "Connect Google and read a document."}</pre>
        </section>

        <section className="panel action">
          <div className="panel-title">
            <h2>Proposed action</h2>
            {action && <span>{action.status}</span>}
          </div>
          {action ? (
            <>
              <p>{action.summary}</p>
              <p className="muted">{action.rationale}</p>
              <div className="diff">
                <div>
                  <strong>Target</strong>
                  <pre>{action.target_text}</pre>
                </div>
                <div>
                  <strong>Replacement</strong>
                  <pre>{action.replacement_text}</pre>
                </div>
              </div>
              {action.conflict_code && <p className="error">Conflict: {action.conflict_code}</p>}
              <div className="button-row">
                <button onClick={reject} disabled={busy || !["PROPOSED", "APPROVED"].includes(action.status)}>Reject</button>
                <button onClick={approve} disabled={busy || action.status !== "PROPOSED"}>Approve</button>
                <button className="primary" onClick={apply} disabled={busy || action.status !== "APPROVED"}>Apply</button>
              </div>
            </>
          ) : (
            <p className="muted">No proposal yet.</p>
          )}
        </section>

        <section className="panel log">
          <h2>Status</h2>
          <ol>
            {log.map((line) => <li key={line}>{line}</li>)}
          </ol>
        </section>
      </section>
    </main>
  );
}

async function post(path: string, body: unknown) {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body)
    });
  } catch (error) {
    throw new Error(`Cannot reach backend at ${API_BASE}`);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(data?.detail?.code ?? data?.detail?.message ?? response.statusText);
  }
  return data;
}

createRoot(document.getElementById("root")!).render(<App />);
