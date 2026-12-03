import { CheckCircle2, Clipboard, Download, ListChecks, Play, Table2 } from "lucide-react";
import { lazy, Suspense, useEffect, useState } from "react";
import type { Explanation, Optimization, QueryResult, Validation } from "../types";

export function Results({ result, download }: { result: QueryResult; download?: (extension: "csv" | "excel") => void }) {
  const [page, setPage] = useState(0);
  useEffect(() => setPage(0), [result]);
  const pageSize = 25;
  const pages = Math.max(1, Math.ceil(result.rows.length / pageSize));
  return <div className="results">
    <div className="result-info">
      <span><CheckCircle2 size={15} /> {result.row_count} {result.row_count === 1 ? "row" : "rows"} · {result.elapsed_ms} ms</span>
      {download && <div className="button-group">
        <button className="text-button" onClick={() => download("csv")}><Download size={14} /> CSV</button>
        <button className="text-button" onClick={() => download("excel")}>Excel</button>
      </div>}
    </div>
    {result.truncated && <p className="muted">Result limited to {result.row_count} rows.</p>}
    {result.masked && <p className="muted">Sensitive values are redacted.</p>}
    <div className="table-scroll"><table><thead><tr>{result.columns.map((name, i) => <th key={i}>{name}</th>)}</tr></thead>
      <tbody>{result.rows.slice(page * pageSize, (page + 1) * pageSize).map((row, i) =>
        <tr key={i}>{row.map((value, cell) => <td key={cell}>{value === null ? <i>NULL</i> : String(value)}</td>)}</tr>)}</tbody>
    </table></div>
    {pages > 1 && <div className="pagination"><button className="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
      <span>{page + 1} of {pages}</span><button className="secondary" disabled={page + 1 === pages} onClick={() => setPage(page + 1)}>Next</button></div>}
  </div>;
}

const SqlEditor = lazy(() => import("./SqlEditor"));

export function QueryPanel({ sql, onSql, params, onParams, result, validation, dark, busy, enabled,
  query, copy, download, explain, optimized, useOptimized }: {
  sql: string; onSql: (sql: string) => void; params: string; onParams: (value: string) => void;
  result: QueryResult | null; validation: Validation | null; dark: boolean; busy: boolean; enabled: boolean;
  query: (action: "execute" | "validate" | "optimize" | "explain") => void; copy: () => void;
  download: (extension: "csv" | "excel") => void; explain: Explanation | null; optimized: Optimization | null;
  useOptimized: (value: string) => void;
}) {
  const disabled = busy || !enabled || !sql.trim();
  return <aside className="query-panel" aria-label="SQL editor and results">
    <section className="editor-pane">
      <div className="section-head"><h2>SQL editor</h2><button className="icon-button" disabled={!sql} onClick={copy} aria-label="Copy SQL" title="Copy SQL"><Clipboard size={17} /></button></div>
      <div className="editor-frame"><Suspense fallback={<p className="empty-results">Loading editor…</p>}>
        <SqlEditor value={sql} onChange={onSql} dark={dark} />
      </Suspense></div>
      <details className="params"><summary>Parameters</summary><textarea aria-label="Named SQL parameters as JSON" rows={3} value={params} onChange={event => onParams(event.target.value)} /></details>
      <div className="query-actions"><button className="primary" disabled={disabled} onClick={() => query("execute")}><Play size={15} /> Run</button>
        <button className="secondary" disabled={disabled} onClick={() => query("validate")}>Validate</button>
        <button className="secondary" disabled={disabled} onClick={() => query("explain")}>Explain</button>
        <button className="secondary" disabled={disabled} onClick={() => query("optimize")}>Optimize</button>
      </div>
      {validation && <div className={validation.valid ? "validation" : "error"} role="status">
        <strong>{validation.kind === "script" ? "Script draft" : validation.valid ? "Read query validated" : "Validation failed"}</strong>
        {[...validation.errors, ...validation.warnings].map((line, i) => <p key={i}>{line}</p>)}
      </div>}
    </section>
    <section className="results-pane">
      <div className="section-head"><h2>Query results</h2><Table2 size={17} className="muted" /></div>
      {result ? <Results result={result} download={download} /> : <p className="empty-results">Run a read query to see its rows here.</p>}
      {explain && <div className="diagnostics"><h3>Execution plan</h3>{explain.notes.map(note => <p key={note}>{note}</p>)}<Results result={explain.plan} /></div>}
      {optimized && <div className="diagnostics"><h3><ListChecks size={17} /> Optimization</h3>
        <ul>{[...optimized.explanation, ...optimized.index_recommendations, ...optimized.trade_offs].map((line, i) => <li key={i}>{line}</li>)}</ul>
        {optimized.optimized_query && <button className="secondary" onClick={() => useOptimized(optimized.optimized_query!)}>Use suggested SQL</button>}
      </div>}
    </section>
  </aside>;
}
