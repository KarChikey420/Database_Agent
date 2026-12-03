import { X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Api, message } from "../services/api";
import { databaseNames } from "../types";
import type { Connection, DatabaseType } from "../types";

const ports = { postgresql: 5432, mysql: 3306, mssql: 1433 };

export function ConnectionDialog({ api, close, saved }: {
  api: Api; close: () => void; saved: (connection: Connection) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [type, setType] = useState<DatabaseType>("sqlite");
  const [url, setUrl] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { dialog.current?.showModal(); }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const action = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value");
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    const split = (key: string) => String(fields[key] ?? "").split(",").map(item => item.trim()).filter(Boolean);
    const data = {
      ...fields, db_type: type, port: fields.port ? Number(fields.port) : null,
      allowed_schemas: split("allowed_schemas"), allowed_tables: split("allowed_tables"),
      masked_columns: split("masked_columns"), sap_business_one: fields.sap_business_one === "on",
    };
    setBusy(true); setError(""); setNotice("");
    try {
      if (action === "test") {
        const result = await api.post<{ dialect: string }>("/connections/test", data);
        setNotice(`Connection verified (${result.dialect}).`);
      } else saved(await api.post<Connection>("/connections", data));
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(false); }
  }

  return <dialog ref={dialog} onCancel={close} className="modal">
    <form onSubmit={submit}>
      <div className="section-head"><h2>Add a connection</h2><button type="button" className="icon-button" onClick={close} aria-label="Close"><X size={18} /></button></div>
      <label>Connection name<input name="name" required maxLength={100} placeholder="Local analytics" /></label>
      <label>Database type<select value={type} onChange={event => setType(event.target.value as DatabaseType)}>
        {Object.entries(databaseNames).map(([key, name]) => <option value={key} key={key}>{name}</option>)}
      </select></label>
      <label className="check"><input type="checkbox" checked={url} onChange={event => setUrl(event.target.checked)} /> Use a connection URL</label>
      {url ? <label>Connection URL<input name="connection_string" type="password" required autoComplete="off" /></label>
        : <>
          {type !== "sqlite" && <div className="form-grid">
            <label>Host<input name="host" required /></label>
            <label>Port<input name="port" type="number" min={1} max={65535} placeholder={String(ports[type])} /></label>
            <label>Username<input name="username" required autoComplete="off" /></label>
            <label>Password<input name="password" type="password" autoComplete="new-password" /></label>
          </div>}
          <label>{type === "sqlite" ? "Database file" : "Database name"}<input name="database" placeholder={type === "sqlite" ? "demo.db" : undefined} required /></label>
        </>}
      {type !== "sqlite" && <label>TLS<select name="ssl_mode">
        <option value="verify-full">Verify server certificate</option><option value="require">Require encryption</option><option value="disable">Disable for local development</option>
      </select></label>}
      <details><summary>Access settings</summary>
        <label>Allowed schemas<input name="allowed_schemas" placeholder="Comma-separated names" /></label>
        <label>Allowed tables<input name="allowed_tables" placeholder="schema.table, schema.other_table" /></label>
        <label>Mask additional columns<input name="masked_columns" placeholder="column_name, schema.table.column" /></label>
        {type === "mssql" && <label className="check"><input type="checkbox" name="sap_business_one" /> SAP Business One vocabulary</label>}
      </details>
      {error && <p role="alert" className="error">{error}</p>}
      {notice && <p role="status" className="success">{notice}</p>}
      <div className="modal-actions">
        <button className="secondary" value="test" disabled={busy}>Test connection</button>
        <button className="primary" value="save" disabled={busy}>Save connection</button>
      </div>
    </form>
  </dialog>;
}
