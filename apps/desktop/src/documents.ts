import { askEngine } from "./engine";

export type Kind = "cv" | "job";

export interface Line {
  id: string;
  text: string;
  instruction_like: boolean;
}

export interface DocumentSummary {
  id: string;
  kind: Kind;
  name: string;
  added_at: string;
  line_count: number;
}

export interface Document extends DocumentSummary {
  hidden_characters_removed: number;
  lines: Line[];
}

// The engine enforces this limit too. Checking it here avoids loading a huge file into the window.
const LARGEST_FILE = 10 * 1024 * 1024;

export const listDocuments = () => askEngine<DocumentSummary[]>("/documents");

export const readDocument = (id: string) => askEngine<Document>(documentPath(id));

/** The engine refuses if analyses use the document, unless they may be deleted with it. */
export const deleteDocument = (id: string, withAnalyses: boolean) =>
  askEngine<void>(`${documentPath(id)}?with_analyses=${withAnalyses}`, { method: "DELETE" });

export const addPastedText = (kind: Kind, text: string, name: string) =>
  askEngine<Document>("/documents", { method: "POST", body: { kind, text, name } });

export async function addCvFile(file: File): Promise<Document> {
  if (file.size > LARGEST_FILE) {
    throw new Error("This file is larger than 10 MB. Paste your CV text instead.");
  }
  const query = new URLSearchParams({ name: file.name });
  return askEngine<Document>(`/documents/cv-file?${query}`, { method: "POST", body: file });
}

function documentPath(id: string): string {
  return `/documents/${encodeURIComponent(id)}`;
}
