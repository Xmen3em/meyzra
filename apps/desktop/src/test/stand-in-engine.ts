// Stands in for the two outer edges: the shell's commands, and the HTTP requests to the engine.
import { mockIPC } from "@tauri-apps/api/mocks";
import { fetch } from "@tauri-apps/plugin-http";
import { vi } from "vitest";
import type { Analysis, EmbeddingModel } from "../analyses";
import type { Document, Kind } from "../documents";

const token = "a".repeat(64);
const address = "http://127.0.0.1:50123";
export const scanMessage = "This file has no readable text. Paste your CV text instead.";

/** What the engine has stored, newest first, as the real one lists it. */
export const engine = {
  documents: [] as Document[],
  analyses: [] as Analysis[],
  model: {} as EmbeddingModel,
  requests: [] as { method: string; path: string; body: unknown }[],
};

export function startStandInEngine() {
  engine.documents = [];
  engine.analyses = [];
  engine.requests = [];
  engine.model = {
    name: "blink-8M",
    license: "MIT",
    host: "huggingface.co",
    size_bytes: 31_438_592,
    state: "ready",
    downloaded_bytes: 31_438_592,
    problem: null,
  };
  window.location.hash = "";
  mockIPC((command) => {
    if (command === "connect_engine") return { port: 50123, token };
  });
  vi.mocked(fetch).mockImplementation(async (input, options) => {
    const request = new Request(input as string, options);
    const url = new URL(request.url);
    if (url.origin !== address || request.headers.get("Authorization") !== `Bearer ${token}`) {
      throw new Error(`Unexpected request to ${request.url}`);
    }
    const isJson = request.headers.get("Content-Type") === "application/json";
    const body = isJson ? await request.json() : await request.arrayBuffer();
    if (url.pathname !== "/health") {
      engine.requests.push({ method: request.method, path: url.pathname + url.search, body });
    }
    return answer(request.method, url, body);
  });
}

export function store(
  kind: Kind,
  name: string,
  lines: string[],
  extra: Partial<Document> = {},
): Document {
  const document: Document = {
    id: `document-${engine.documents.length + 1}`,
    kind,
    name,
    added_at: "2026-12-23T09:30:00Z",
    line_count: lines.length,
    hidden_characters_removed: 0,
    lines: lines.map((text, index) => ({
      id: `L${index + 1}`,
      text,
      instruction_like: text.startsWith("Ignore"),
    })),
    ...extra,
  };
  engine.documents.unshift(document);
  return document;
}

/** An analysis with one requirement, related to the first line of the CV. */
export function storeAnalysis(cv: Document, job: Document): Analysis {
  const analysis: Analysis = {
    id: `analysis-${engine.analyses.length + 1}`,
    mode: "similarity",
    created_at: "2026-12-24T09:30:00Z",
    cv: { id: cv.id, name: cv.name },
    job: { id: job.id, name: job.name },
    requirement_count: 1,
    requirements: [
      { id: "R1", text: job.lines[0].text, coverage: "unknown", related_line_ids: ["L1"] },
    ],
  };
  engine.analyses.unshift(analysis);
  return analysis;
}

const refuse = (status: number, detail: string) => Response.json({ detail }, { status });
const done = () => new Response(null, { status: 204 });

function answer(method: string, url: URL, body: unknown): Response {
  const [, collection, id] = url.pathname.split("/");
  if (collection === "health") return Response.json({ status: "ok", version: "9.8.7" });
  if (collection === "embedding-model") return answerModel(method);
  if (collection === "analyses") return answerAnalyses(method, id, body);
  return answerDocuments(method, url, id, body);
}

function answerModel(method: string): Response {
  if (method === "POST") engine.model = { ...engine.model, state: "downloading", problem: null };
  return Response.json(engine.model);
}

function answerAnalyses(method: string, id: string | undefined, body: unknown): Response {
  if (!id && method === "GET") {
    return Response.json(engine.analyses.map(({ requirements, ...summary }) => summary));
  }
  if (!id) {
    if (engine.model.state !== "ready") return refuse(409, "Download the model first.");
    const { cv_id, job_id } = body as { cv_id: string; job_id: string };
    const byId = (wanted: string) => engine.documents.find((document) => document.id === wanted)!;
    return Response.json(storeAnalysis(byId(cv_id), byId(job_id)), { status: 201 });
  }
  const found = engine.analyses.find((analysis) => analysis.id === id);
  if (!found) return refuse(404, "This analysis no longer exists.");
  if (method === "GET") return Response.json(found);
  engine.analyses = engine.analyses.filter((analysis) => analysis !== found);
  return done();
}

function answerDocuments(method: string, url: URL, id: string, body: unknown): Response {
  if (!id && method === "GET") {
    return Response.json(
      engine.documents.map(({ lines, hidden_characters_removed, ...summary }) => summary),
    );
  }
  if (!id) {
    const { kind, text, name } = body as { kind: Kind; text: string; name: string };
    if (!text.trim()) return refuse(422, "There is no text to read here.");
    const lines = text.split("\n");
    return Response.json(store(kind, name || lines[0], lines), { status: 201 });
  }
  if (id === "cv-file") {
    const content = new TextDecoder().decode(body as ArrayBuffer);
    if (content === "scan") return refuse(422, scanMessage);
    const document = store("cv", url.searchParams.get("name") ?? "", [content]);
    return Response.json(document, { status: 201 });
  }
  const found = engine.documents.find((document) => document.id === id);
  if (!found) return refuse(404, "This document no longer exists.");
  if (method === "GET") return Response.json(found);
  const unused = engine.analyses.filter(({ cv, job }) => cv.id !== id && job.id !== id);
  if (unused.length < engine.analyses.length && url.searchParams.get("with_analyses") !== "true") {
    return refuse(409, "Analyses use this document.");
  }
  engine.analyses = unused;
  engine.documents = engine.documents.filter((document) => document !== found);
  return done();
}
