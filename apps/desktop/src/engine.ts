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

// The HTTP plugin follows the system's proxy settings, which would send the token to the proxy.
// Naming a proxy turns that off, and `noProxy` then makes engine requests go direct.
const directToEngine = { all: { url: "http://127.0.0.1:9", noProxy: "127.0.0.1" } };

/** Asks the shell for a running engine, then checks that it answers. */
export async function connectToEngine(restart: boolean): Promise<EngineHealth> {
  const { port, token } = await invoke<EngineConnection>("connect_engine", { restart });
  const response = await fetch(`http://127.0.0.1:${port}/health`, {
    headers: { Authorization: `Bearer ${token}` },
    proxy: directToEngine,
    maxRedirections: 0,
    connectTimeout: 5000,
  });
  if (!response.ok) {
    throw new Error(`The engine refused the connection (status ${response.status}).`);
  }
  return response.json();
}
