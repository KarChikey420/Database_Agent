import { Database, DatabaseZap, LogOut, MessageSquare, Plus, RefreshCw, Send, Settings } from "lucide-react";
import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ConnectionDialog } from "../components/ConnectionDialog";
import { Relations, SchemaTree, TablePanel } from "../components/Explorer";
import { QueryPanel } from "../components/QueryPanel";
import { Api, message } from "../services/api";
import { databaseNames } from "../types";
import type { Answer, Catalog, Connection, Conversation, Explanation, Mode, Optimization, QueryHistory, QueryResult,
  Relationship, Scalar, Table, Turn, Validation } from "../types";

type View = "chat" | "table" | "relations" | "history" | "settings";

const modes: Record<Mode, string> = { read: "Read", generate: "Generate SQL", explorer: "Explore", developer: "Developer" };
const stages: Record<string, string> = {
  connection_resolver: "Resolving connection", schema_retriever: "Retrieving schema", query_planner: "Planning query",
  sql_generator: "Generating SQL", sql_validator: "Validating SQL", query_executor: "Running read query",
  error_correction: "Correcting SQL", result_analyzer: "Analyzing results",
};

export function Workspace({ api, signOut }: { api: Api; signOut: () => void }) {
  const [connections, setConnections] = useState<Connection[]>([]);
  const [id, setId] = useState("");
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [selected, setSelected] = useState<Table | null>(null);
  const [relations, setRelations] = useState<Relationship[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [audit, setAudit] = useState<QueryHistory[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversation, setConversation] = useState<string>();
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<Mode>("read");
  const [view, setView] = useState<View>("chat");
  const [sql, setSql] = useState("");
  const [parameters, setParameters] = useState("{}");
  const [result, setResult] = useState<QueryResult | null>(null);
  const [validation, setValidation] = useState<Validation | null>(null);
  const [explain, setExplain] = useState<Explanation | null>(null);
  const [optimized, setOptimized] = useState<Optimization | null>(null);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [dialog, setDialog] = useState(false);
  const [dark, setDark] = useState(() => localStorage.getItem("databridge-theme") === "dark");

  const active = connections.find(connection => connection.id === id);

  useEffect(() => {
    let current = true;
    api.get<Connection[]>("/connections").then(list => {
      if (!current) return;
      setConnections(list); setId(list[0]?.id ?? "");
    }).catch(failure => { if (current) setError(message(failure)); });
    return () => { current = false; };
  }, [api]);

  useEffect(() => {
    if (!id) return;
    let current = true;
    api.get<Catalog>(`/schema/${id}/tables`).then(value => {
      if (current) setCatalog(value);
    }).catch(failure => { if (current) setError(message(failure)); });
    return () => { current = false; };
  }, [api, id]);

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("databridge-theme", dark ? "dark" : "light");
  }, [dark]);

  async function task(label: string, action: () => Promise<void>) {
    setBusy(label); setError(""); setNotice("");
    try { await action(); }
    catch (failure) { setError(message(failure)); }
    finally { setBusy(""); }
  }

  function resetQuery() {
    setSql(""); setParameters("{}"); setResult(null); setValidation(null); setExplain(null); setOptimized(null);
  }

  function newChat() {
    setTurns([]); setConversation(undefined); setQuestion(""); setView("chat"); resetQuery();
  }

  function switchConnection(next: string) {
    if (id === next) return;
    setId(next); setCatalog(null); setSelected(null); setRelations([]); setError(""); newChat();
  }

  function showAnswer(answer: Answer) {
    setSql(answer.sql); setParameters(JSON.stringify(answer.parameters, null, 2)); setResult(answer.result);
    setValidation(answer.validation); setExplain(null); setOptimized(null);
  }

  function editSql(value: string) {
    setSql(value); setValidation(null); setExplain(null); setOptimized(null);
  }

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    if (!id || !text || busy) return;
    await task("Starting agent", async () => {
      const answer = await api.chat({ question: text, mode, connection_id: id, conversation_id: conversation },
        node => { if (stages[node]) setBusy(stages[node]); });
      setTurns(previous => [...previous, { question: text, response: answer }]);
      setConversation(answer.conversation_id ?? undefined);
      showAnswer(answer);
      setQuestion("");
    });
  }

  async function query(action: "execute" | "validate" | "optimize" | "explain") {
    await task({ execute: "Running query", validate: "Validating SQL", optimize: "Analyzing SQL", explain: "Fetching query plan" }[action], async () => {
      let bindings: Record<string, Scalar>;
      try {
        bindings = JSON.parse(parameters);
        if (!bindings || typeof bindings !== "object" || Array.isArray(bindings)
          || Object.values(bindings).some(value => value !== null && !["string", "number", "boolean"].includes(typeof value))) throw new Error();
      } catch { throw new Error("Parameters must be a JSON object with scalar values."); }
      const data = { connection_id: id, sql, parameters: bindings };
      if (action === "execute") {
        setResult(null);
        setResult(await api.post<QueryResult>("/agent/execute", data));
      } else if (action === "validate") setValidation(await api.post<Validation>("/agent/validate", data));
      else if (action === "optimize") setOptimized(await api.post<Optimization>("/agent/optimize", data));
      else setExplain(await api.post<Explanation>("/agent/explain", data));
    });
  }

  function describe(key: string) {
    return task("Loading table", async () => {
      setSelected(await api.get<Table>(`/schema/${id}/tables/${encodeURIComponent(key)}`));
      setView("table");
    });
  }

  function showRelationships() {
    setView("relations");
    if (id) return task("Loading relationships", async () => setRelations(await api.get<Relationship[]>(`/schema/${id}/relationships`)));
  }

  async function showHistory() {
    setView("history");
    await task("Loading history", async () => {
      const [threads, history] = await Promise.all([
        api.get<Conversation[]>("/conversations"), api.get<QueryHistory[]>("/agent/history"),
      ]);
      setConversations(threads); setAudit(history);
    });
  }

  async function openConversation(thread: Conversation) {
    await task("Loading conversation", async () => {
      const entry = await api.get<{ turns: Turn[] }>(`/conversations/${thread.id}`);
      if (thread.connection_id !== id) switchConnection(thread.connection_id);
      setTurns(entry.turns); setConversation(thread.id); setView("chat");
      const last = entry.turns.at(-1);
      if (last) showAnswer(last.response);
    });
  }

  function removeConnection() {
    if (!active || !window.confirm(`Delete ${active.name} and its saved conversations?`)) return;
    return task("Removing connection", async () => {
      await api.delete(`/connections/${active.id}`);
      const remaining = connections.filter(item => item.id !== active.id);
      setConnections(remaining);
      switchConnection(remaining[0]?.id ?? "");
    });
  }

  return <div className="app-shell">
    <header className="topbar">
      <div className="brand"><div className="brand-mark"><DatabaseZap size={22} /></div><strong>DataBridge AI</strong></div>
      <nav aria-label="Workspace views">
        <button className={view === "chat" || view === "table" ? "active" : ""} onClick={() => setView("chat")} disabled={!!busy}>Workspace</button>
        <button className={view === "relations" ? "active" : ""} onClick={showRelationships} disabled={!id || !!busy}>Relationships</button>
        <button className={view === "history" ? "active" : ""} onClick={showHistory} disabled={!!busy}>History</button>
      </nav>
      <div className="button-group">
        <button className="icon-button" aria-label="Settings" title="Settings" onClick={() => setView("settings")}><Settings size={18} /></button>
        <button className="icon-button" aria-label="Sign out" title="Sign out" onClick={signOut}><LogOut size={18} /></button>
      </div>
    </header>
    <div className="work-grid">
      <aside className="sidebar" aria-label="Connections and schema explorer">
        <div className="section-head"><h2>Connections</h2><button className="icon-button" aria-label="Add connection" title="Add connection" onClick={() => setDialog(true)} disabled={!!busy}><Plus size={19} /></button></div>
        <div className="connection-list">
          {connections.map(item => <button key={item.id} className={id === item.id ? "selected" : ""} onClick={() => switchConnection(item.id)} disabled={!!busy}>
            <span className="connection-icon"><Database size={16} /></span><span><strong>{item.name}</strong><small>{databaseNames[item.db_type]}</small></span>
          </button>)}
          {!connections.length && <button className="secondary" onClick={() => setDialog(true)}>Add a connection</button>}
        </div>
        <div className="section-head schema-heading"><h2>Schema explorer</h2>
          <button className="icon-button" aria-label="Refresh schema" title="Refresh schema" disabled={!id || !!busy}
            onClick={() => task("Refreshing schema", async () => {
              setCatalog(await api.post<Catalog>(`/schema/${id}/refresh`)); setSelected(null); setView("chat");
            })}><RefreshCw size={15} /></button>
        </div>
        <SchemaTree catalog={catalog} selected={selected} choose={table => { if (!busy) void describe(`${table.schema_name}.${table.name}`); }} />
        {catalog && <small className="schema-version">Schema version {catalog.version}</small>}
      </aside>
      <main className="center">
        <div className="workspace-head"><div><h1>{active?.name ?? "Workspace"}</h1><p>{active ? `${databaseNames[active.db_type]} · Read-only execution` : "Connect a database to explore its schema and data."}</p></div>
          <button className="secondary" onClick={newChat} disabled={!!busy}><Plus size={16} /> New chat</button>
        </div>
        {(error || notice || busy) && <div role={error ? "alert" : "status"} className={error ? "banner error" : "banner"}>
          {error || notice || `${busy}…`}</div>}
        {view === "chat" && <>
          <div className="conversation" aria-live="polite">
            {!turns.length && <div className="chat-empty"><div className="empty-icon"><MessageSquare size={28} /></div>
              <h2>Ask about your data</h2><p>{active ? "Describe a report or ask about the tables in this connection." : "Add a connection to start exploring."}</p></div>}
            {turns.map((turn, index) => <article className="turn" key={index}>
              <p className="user-message">{turn.question}</p>
              <div className="assistant-message"><span className="assistant-name"><DatabaseZap size={16} /> DataBridge AI</span>
                <p>{turn.response.message}</p>
                {turn.response.assumptions.length > 0 && <ul>{turn.response.assumptions.map((assumption, i) => <li key={i}>{assumption}</li>)}</ul>}
                {turn.response.tables.length > 0 && turn.response.mode === "explorer" && <div className="button-group">
                  {turn.response.tables.map(key => <button className="secondary" key={key} onClick={() => describe(key)} disabled={!!busy}>{key}</button>)}
                </div>}
                {turn.response.sql && <button className="text-button" onClick={() => showAnswer(turn.response)} disabled={!!busy}>Open SQL and results</button>}
              </div>
            </article>)}
          </div>
          <form className="composer" onSubmit={send}>
            <label className="sr-only" htmlFor="question">Question</label>
            <textarea id="question" value={question} placeholder="Ask a question about this database…" rows={3} maxLength={6000}
              onChange={event => setQuestion(event.target.value)} disabled={!id || !!busy} />
            <div className="section-head"><select aria-label="Agent mode" value={mode} onChange={event => setMode(event.target.value as Mode)} disabled={!!busy}>
              {Object.entries(modes).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
              <button className="primary" disabled={!id || !question.trim() || !!busy}><Send size={16} /> Send</button></div>
          </form>
        </>}
        {view === "table" && selected && <TablePanel table={selected} busy={!!busy} sample={() =>
          task("Reading sample", async () => setResult(await api.get<QueryResult>(
            `/schema/${id}/tables/${encodeURIComponent(`${selected.schema_name}.${selected.name}`)}/sample`)))} />}
        {view === "relations" && <Relations relations={relations} refresh={showRelationships} choose={describe} />}
        {view === "history" && <section className="detail-view"><h2>Conversations</h2>
          {conversations.length === 0 && <p className="muted">No saved conversations.</p>}
          {conversations.map(thread => <div key={thread.id} className="history-row">
            <button className="text-button" onClick={() => openConversation(thread)} disabled={!!busy}>{thread.title}</button>
            <button className="secondary" disabled={!!busy} onClick={() => {
              if (window.confirm("Delete this conversation?")) void task("Deleting conversation", async () => {
                await api.delete(`/conversations/${thread.id}`);
                setConversations(list => list.filter(item => item.id !== thread.id));
                if (conversation === thread.id) setConversation(undefined);
              });
            }}>Delete</button>
          </div>)}
          <h2>Query activity</h2>
          {audit.length === 0 && <p className="muted">No queries have been run.</p>}
          {audit.map(entry => <div className="history-row" key={entry.id}>
            <span>{entry.operation} · {entry.outcome}</span><small>{entry.created}{entry.elapsed_ms === null ? "" : ` · ${entry.elapsed_ms} ms`}</small>
          </div>)}
        </section>}
        {view === "settings" && <section className="detail-view"><h2>Settings</h2>
          <label>Appearance<select value={dark ? "dark" : "light"} onChange={event => setDark(event.target.value === "dark")}>
            <option value="light">Light</option><option value="dark">Dark</option></select></label>
          {active && <><h3>Active connection</h3><p>{active.name} · {active.database}</p>
            <button className="secondary danger" onClick={removeConnection} disabled={!!busy}>Delete connection</button></>}
        </section>}
      </main>
      <QueryPanel sql={sql} onSql={editSql} params={parameters} onParams={setParameters} result={result}
        validation={validation} dark={dark} busy={!!busy} enabled={!!id} query={query}
        copy={() => task("Copying SQL", async () => { await navigator.clipboard.writeText(sql); setNotice("SQL copied."); })}
        download={extension => task("Exporting results", async () => {
          if (result) await api.download(`/export/${extension}`, result, extension === "csv" ? "results.csv" : "results.xlsx");
        })}
        explain={explain} optimized={optimized} useOptimized={editSql} />
    </div>
    {dialog && <ConnectionDialog api={api} close={() => setDialog(false)} saved={connection => {
      setConnections(list => [...list, connection]); switchConnection(connection.id); setDialog(false);
    }} />}
  </div>;
}
