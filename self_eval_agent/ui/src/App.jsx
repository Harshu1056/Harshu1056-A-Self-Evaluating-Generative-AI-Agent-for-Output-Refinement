import { useEffect, useRef, useState } from "react";
import Composer from "./components/Composer";
import Message from "./components/Message";
import Sidebar from "./components/Sidebar";
import { useRun } from "./hooks/useRun";
import { clearActiveRun, loadActiveRun, loadHistory, loadTheme, saveHistory, saveTheme } from "./lib/history";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8010";
const SUPPORTED_TYPES = ["pdf", "docx", "xlsx", "xls", "csv", "txt", "md", "json", "pptx"];
const MAX_CONTEXT_TURNS = 6;

function createId() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function normalizeChat(item) {
  if (Array.isArray(item?.turns)) return item;
  if (!item?.query) return item;
  return {
    ...item,
    turns: [{
      id: `${item.id || createId()}-turn`,
      query: item.query,
      documentContext: item.documentContext,
      result: item.result,
      outcome: item.result ? "completed" : null,
    }],
  };
}

function buildPipelineQuery(chat, message, documentContext) {
  const priorTurns = (chat?.turns || []).filter((turn) => turn.result).slice(-MAX_CONTEXT_TURNS);
  const transcript = priorTurns.map((turn) => {
    const answer = turn.result?.iterations?.at(-1)?.refined_response || turn.result?.final_response || "";
    return `User: ${turn.query}\nAssistant: ${answer}`;
  }).join("\n\n");
  const continuation = transcript
    ? `Continue this conversation using the prior context below. Answer the current user message directly.\n\n${transcript}\n\nCurrent user message: ${message}`
    : message;
  const documentPrompt = documentContext
    ? `\n\nUse the following extracted file context as the primary source. Do not invent details not supported by it.\n\nFile: ${documentContext.filename}\n${documentContext.text || ""}`
    : "";
  return `${continuation}${documentPrompt}`;
}

export default function App() {
  const [settings, setSettings] = useState(null);
  const [query, setQuery] = useState("");
  const [documentContext, setDocumentContext] = useState(null);
  const [isReadingDocument, setIsReadingDocument] = useState(false);
  const [history, setHistory] = useState(() => loadHistory().map(normalizeChat));
  const [activeChat, setActiveChat] = useState(null);
  const [activeTurnId, setActiveTurnId] = useState(null);
  const [error, setError] = useState("");
  const [theme, setTheme] = useState(loadTheme);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const chatEndRef = useRef(null);
  const { status: runStatus, isRunning, isStopping, start, resume, cancel } = useRun();

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    saveTheme(theme);
  }, [theme]);

  useEffect(() => {
    fetch(`${API_BASE_URL}/api/settings`)
      .then((response) => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then(setSettings)
      .catch(() => setError(`Backend settings could not be loaded. Start the API server at ${API_BASE_URL}.`));
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [activeChat?.turns.length, activeTurnId]);

  useEffect(() => {
    const active = loadActiveRun();
    if (!active?.runId || !active.chat || !active.turnId) return;
    setActiveChat(active.chat);
    setActiveTurnId(active.turnId);
    resume(active.runId).then((next) => completeRun(next, active.chat, active.turnId)).catch((runError) => {
      if (runError.name !== "AbortError") completeRun({ kind: "failed", data: { error: runError.message } }, active.chat, active.turnId);
    });
  }, []);

  function saveChat(chat) {
    const storedChat = { ...chat, query: chat.turns[0]?.query || "Untitled chat" };
    setHistory((current) => {
      const next = [storedChat, ...current.filter((item) => item.id !== storedChat.id)].slice(0, 20);
      saveHistory(next);
      return next;
    });
  }

  function updateTurn(chat, turnId, patch) {
    return { ...chat, turns: chat.turns.map((turn) => turn.id === turnId ? { ...turn, ...patch } : turn) };
  }

  function completeRun(next, chat, turnId) {
    if (next.kind === "completed") {
      const completedChat = updateTurn(chat, turnId, { result: next.data.result, outcome: "completed", error: "" });
      setActiveChat(completedChat);
      saveChat(completedChat);
      setActiveTurnId(null);
      return;
    }
    const stopped = next.kind === "cancelled";
    const updatedChat = updateTurn(chat, turnId, {
      outcome: stopped ? "cancelled" : "failed",
      error: stopped ? "" : next.data?.error || "The pipeline could not complete.",
    });
    setActiveChat(updatedChat);
    setActiveTurnId(null);
  }

  async function handleSend(forcedQuery, forcedDocument = documentContext) {
    const message = (typeof forcedQuery === "string" ? forcedQuery : query).trim();
    if (!message || isRunning) return;
    setError("");
    const baseChat = activeChat || { id: createId(), createdAt: new Date().toISOString(), turns: [] };
    const turn = { id: createId(), query: message, documentContext: forcedDocument, outcome: null };
    const chat = { ...baseChat, turns: [...baseChat.turns, turn] };
    setActiveChat(chat);
    setActiveTurnId(turn.id);
    setQuery("");
    try {
      const next = await start(buildPipelineQuery(baseChat, message, forcedDocument), { chat, turnId: turn.id });
      completeRun(next, chat, turn.id);
    } catch (runError) {
      if (runError.name !== "AbortError") {
        clearActiveRun();
        completeRun({ kind: "failed", data: { error: runError.message || "The pipeline could not complete." } }, chat, turn.id);
      }
    }
  }

  async function handleStop() {
    try {
      await cancel();
    } catch (stopError) {
      setError(stopError.message || "The stop request failed.");
    }
  }

  async function handleDocumentUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    const extension = file.name.split(".").pop()?.toLowerCase();
    if (!SUPPORTED_TYPES.includes(extension)) {
      setError("Choose a supported file type.");
      return;
    }
    setIsReadingDocument(true);
    setError("");
    setDocumentContext(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await fetch(`${API_BASE_URL}/api/documents/extract`, { method: "POST", body: formData });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "The file could not be read.");
      setDocumentContext(data);
    } catch (uploadError) {
      setError(uploadError.message || "The file could not be read.");
    } finally {
      setIsReadingDocument(false);
    }
  }

  function newRun() {
    setActiveChat(null);
    setActiveTurnId(null);
    setQuery("");
    setDocumentContext(null);
    setError("");
    setSidebarOpen(false);
  }

  function selectHistory(item) {
    setActiveChat(normalizeChat(item));
    setActiveTurnId(null);
    setQuery("");
    setDocumentContext(null);
    setSidebarOpen(false);
  }

  function removeHistory(id) {
    setHistory((current) => {
      const next = current.filter((item) => item.id !== id);
      saveHistory(next);
      return next;
    });
    if (activeChat?.id === id) newRun();
  }

  function clearHistory() {
    setHistory([]);
    saveHistory([]);
    if (activeChat?.id) newRun();
  }

  function copyAnswer(turn) {
    const answer = turn?.result?.iterations?.at(-1)?.refined_response || turn?.result?.final_response;
    if (answer) navigator.clipboard?.writeText(answer);
  }

  return <div className="app-shell">
    <Sidebar history={history} activeId={activeChat?.id} onNewRun={newRun} onSelectHistory={selectHistory} onRemoveHistory={removeHistory} onClearHistory={clearHistory} settings={settings} theme={theme} onTheme={setTheme} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
    {sidebarOpen ? <button className="drawer-scrim" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} /> : null}
    <main className="main-area">
      <header className="topbar"><button className="hamburger" type="button" aria-label="Open navigation" onClick={() => setSidebarOpen(true)}>☰</button><div><h1>Self-Evaluating Agent</h1><span className="model-chip">{settings?.generator_model || "Local model"}</span></div></header>
      <section className="chat-scroll" aria-label="Conversation"><div className="chat-column">
        {!activeChat ? <div className="empty-chat"><div className="assistant-avatar">SE</div><h2>How can I help?</h2><p>Ask a question or attach a document for a locally evaluated answer.</p></div> : activeChat.turns.map((turn) => <Message key={turn.id} run={turn} runStatus={turn.id === activeTurnId ? runStatus : null} isRunning={turn.id === activeTurnId && isRunning} outcome={turn.outcome} threshold={Number(settings?.quality_threshold) || 7.5} onCopy={() => copyAnswer(turn)} onRegenerate={() => handleSend(turn.query, turn.documentContext)} />)}
        {error ? <p className="page-error">{error}</p> : null}
        <div ref={chatEndRef} />
      </div></section>
      <Composer query={query} onQueryChange={setQuery} onSend={handleSend} onStop={handleStop} isRunning={isRunning} isStopping={isStopping} documentContext={documentContext} isReadingDocument={isReadingDocument} onFileChange={handleDocumentUpload} onRemoveFile={() => setDocumentContext(null)} />
    </main>
  </div>;
}
