import { invoke } from "@tauri-apps/api/core";
import { fetch } from "@tauri-apps/plugin-http";

interface EngineConnection {
  port: number;
  token: string;
}

export interface EngineHealth {
  status: "ok";
  version: string;
}

export interface EngineRequest {
  method?: "GET" | "POST" | "DELETE";
  /** A file is sent as it is, anything else as JSON. */
  body?: File | object;
}

// The HTTP plugin follows the system's proxy settings, which would send the token to the proxy.
// Naming a proxy turns that off, and `noProxy` then makes engine requests go direct.
const directToEngine = { all: { url: "http://127.0.0.1:9", noProxy: "127.0.0.1" } };

/** Asks the shell for a running engine, then checks that it answers. */
export async function connectToEngine(restart: boolean): Promise<EngineHealth> {
  const response = await send("/health", {}, restart);
  if (!response.ok) {
    throw new Error(`The engine refused the connection (status ${response.status}).`);
  }
  return response.json();
}

/** Sends a request to the engine. A refusal becomes an error with the engine's own message. */
export async function askEngine<Answer>(
  path: string,
  request: EngineRequest = {},
): Promise<Answer> {
  const response = await send(path, request);
  if (!response.ok) throw new Error(await refusalReason(response));
  // 204: done, with nothing to return.
  return response.status === 204 ? (undefined as Answer) : response.json();
}

async function send(path: string, { method, body }: EngineRequest, restart = false) {
  // The shell returns the engine that is already running, or starts one if it has stopped.
  const { port, token } = await invoke<EngineConnection>("connect_engine", { restart });
  const isFile = body instanceof File;
  const headers = new Headers({ Authorization: `Bearer ${token}` });
  if (body) headers.set("Content-Type", isFile ? "application/octet-stream" : "application/json");
  return fetch(`http://127.0.0.1:${port}${path}`, {
    method,
    headers,
    body: isFile ? await body.arrayBuffer() : body && JSON.stringify(body),
    proxy: directToEngine,
    maxRedirections: 0,
    connectTimeout: 5000,
  });
}

async function refusalReason(response: Response): Promise<string> {
  const answer = await response.json().catch(() => null);
  return typeof answer?.detail === "string"
    ? answer.detail
    : `The engine couldn't do that (status ${response.status}).`;
}

export function reasonOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
