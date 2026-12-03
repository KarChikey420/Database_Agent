import type { Answer, Mode } from "../types";

export class Api {
  constructor(private token = "") {}

  private async request(path: string, method: string, data?: unknown): Promise<Response> {
    const headers = new Headers();
    if (this.token) headers.set("Authorization", `Bearer ${this.token}`);
    if (data !== undefined) headers.set("Content-Type", "application/json");
    const response = await fetch(`/api${path}`, {
      method, headers, body: data === undefined ? undefined : JSON.stringify(data),
    });
    if (!response.ok) {
      const detail = await response.json().catch(() => null);
      throw new Error(detail?.error?.message ?? `Request failed (${response.status}).`);
    }
    return response;
  }

  async get<T>(path: string): Promise<T> {
    return (await this.request(path, "GET")).json();
  }

  async post<T>(path: string, data?: unknown): Promise<T> {
    return (await this.request(path, "POST", data)).json();
  }

  async delete(path: string): Promise<void> {
    await this.request(path, "DELETE");
  }

  async download(path: string, data: unknown, filename: string): Promise<void> {
    const response = await this.request(path, "POST", data);
    const url = URL.createObjectURL(await response.blob());
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async chat(
    data: { question: string; mode: Mode; connection_id: string; conversation_id?: string },
    progress: (node: string) => void,
  ): Promise<Answer> {
    const response = await this.request("/agent/chat/stream", "POST", data);
    const reader = response.body?.pipeThrough(new TextDecoderStream()).getReader();
    if (!reader) throw new Error("The browser could not open the agent stream.");
    let buffer = "";
    try {
      for (;;) {
        const { value, done } = await reader.read();
        if (done) throw new Error("The agent stream ended before returning a response.");
        buffer += value;
        let end = buffer.indexOf("\n\n");
        while (end !== -1) {
          const event = buffer.slice(0, end);
          buffer = buffer.slice(end + 2);
          const kind = event.split("\n").find(line => line.startsWith("event: "))?.slice(7);
          const content = event.split("\n").find(line => line.startsWith("data: "))?.slice(6);
          if (content) {
            const payload = JSON.parse(content);
            if (kind === "error") throw new Error(payload.message);
            if (kind === "result") return payload as Answer;
            if (kind === "progress") progress(payload.node);
          }
          end = buffer.indexOf("\n\n");
        }
      }
    } finally {
      await reader.cancel().catch(() => {});
    }
  }
}

export function message(error: unknown): string {
  return error instanceof Error ? error.message : "The request failed. Please try again.";
}
