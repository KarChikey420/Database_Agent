import { DatabaseZap } from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";
import { Api, message } from "../services/api";

export function Login({ signedIn }: { signedIn: (token: string) => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const session = await new Api().post<{ access_token: string }>("/auth/login", Object.fromEntries(fields));
      signedIn(session.access_token);
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(false); }
  }

  return <main className="login-screen">
    <form className="login-card" onSubmit={login}>
      <div className="brand-mark"><DatabaseZap size={25} /></div>
      <h1>DataBridge AI</h1>
      <p>Sign in to your database workspace.</p>
      <label>Username<input name="username" autoComplete="username" required autoFocus /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
    </form>
  </main>;
}
