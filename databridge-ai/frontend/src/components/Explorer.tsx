import { CircleDot, Database, KeyRound, Network, RefreshCw, Table2 } from "lucide-react";
import type { Catalog, Relationship, SchemaObject, Table } from "../types";

export function SchemaTree({ catalog, selected, choose }: {
  catalog: Catalog | null; selected: Table | null; choose: (table: SchemaObject) => void;
}) {
  if (!catalog) return <p className="muted sidebar-text">Select a connection to load its schema.</p>;
  if (!catalog.tables.length) return <p className="muted sidebar-text">This connection has no available objects.</p>;
  return <div className="schema-tree">
    {catalog.schemas.map(schema => <details key={schema} open>
      <summary><Database size={14} />{schema}</summary>
      {catalog.tables.filter(object => object.schema_name === schema).map(object =>
        <button className={selected?.name === object.name && selected?.schema_name === schema ? "selected" : ""}
          key={object.name} onClick={() => choose(object)}>
          <Table2 size={14} /> <span>{object.name}</span>{object.kind === "view" && <small>View</small>}
        </button>)}
    </details>)}
  </div>;
}

export function TablePanel({ table, sample, busy }: { table: Table; sample: () => void; busy: boolean }) {
  return <section className="detail-view">
    <div className="section-head"><div><p className="muted">{table.schema_name}</p><h2>{table.name}</h2></div>
      <button className="secondary" onClick={sample} disabled={busy}>Sample rows</button>
    </div>
    {table.description && <p>{table.description}</p>}
    <h3>Columns</h3>
    <div className="table-scroll"><table><thead><tr><th>Name</th><th>Type</th><th>Nullable</th></tr></thead>
      <tbody>{table.columns.map(column => <tr key={column.name}><td>
        {table.primary_keys.includes(column.name) && <KeyRound className="key-icon" size={14} aria-label="Primary key" />}
        {column.name}</td><td>{column.type}</td><td>{column.nullable ? "Yes" : "No"}</td></tr>)}</tbody>
    </table></div>
    {table.indexes.length > 0 && <><h3>Indexes</h3><ul>{table.indexes.map((index, position) =>
      <li key={position}>{index.name ?? "Unique constraint"} · {index.columns.join(", ")}{index.unique ? " · Unique" : ""}</li>)}</ul></>}
    {table.definition && <><h3>View definition</h3><pre>{table.definition}</pre></>}
  </section>;
}

export function Relations({ relations, refresh, choose }: {
  relations: Relationship[]; refresh: () => void; choose: (name: string) => void;
}) {
  return <section className="detail-view">
    <div className="section-head"><h2><Network size={20} /> Relationships</h2>
      <button className="icon-button" onClick={refresh} aria-label="Refresh relationships"><RefreshCw size={16} /></button></div>
    {relations.length === 0 && <p className="muted">No relationships were discovered for this connection.</p>}
    <div className="relationship-list">{relations.map((item, index) => <article key={index} className="relationship" title={item.reason}>
      <button onClick={() => choose(item.source)}><strong>{item.source}</strong><small>{item.source_columns.join(", ")}</small></button>
      <div><span>{item.verified ? "Declared" : "Inferred"}</span><div className={item.verified ? "edge" : "edge inferred"}><CircleDot size={13} /></div></div>
      <button onClick={() => choose(item.target)}><strong>{item.target}</strong><small>{item.target_columns.join(", ")}</small></button>
    </article>)}</div>
  </section>;
}
