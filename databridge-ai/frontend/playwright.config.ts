import { defineConfig } from "@playwright/test";

const python = process.env.DATABRIDGE_PYTHON ?? (process.platform === "win32"
  ? "..\\.venv\\Scripts\\python.exe" : "../.venv/bin/python");

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  timeout: 30_000,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:5173",
    channel: process.env.DATABRIDGE_BROWSER || undefined,
  },
  webServer: [
    { command: `"${python}" ../scripts/smoke_server.py`, url: "http://127.0.0.1:8000/api/ready", timeout: 30_000 },
    { command: "npm run dev -- --host 127.0.0.1 --strictPort", url: "http://127.0.0.1:5173", timeout: 30_000 },
  ],
});
