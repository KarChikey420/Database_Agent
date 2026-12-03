import { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { Login } from "./pages/Login";
import { Workspace } from "./pages/Workspace";
import { Api } from "./services/api";
import "./style.css";

function App() {
  const [token, setToken] = useState("");
  const api = useMemo(() => new Api(token), [token]);
  return token ? <Workspace api={api} signOut={() => setToken("")} /> : <Login signedIn={setToken} />;
}

createRoot(document.getElementById("root")!).render(<App />);
