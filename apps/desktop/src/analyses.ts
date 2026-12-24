import { askEngine } from "./engine";

interface DocumentReference {
  id: string;
  name: string;
}

export interface AnalysisSummary {
  id: string;
  mode: "similarity";
  created_at: string;
  cv: DocumentReference;
  job: DocumentReference;
  requirement_count: number;
}

export interface Requirement {
  id: string;
  text: string;
  /** Without a language model there is no evidence, so nothing else is possible. */
  coverage: "unknown";
  /** Lines of the CV, closest first. */
  related_line_ids: string[];
}

export interface Analysis extends AnalysisSummary {
  requirements: Requirement[];
}

/** The small model that compares lines. It is downloaded once, after the person agrees. */
export interface EmbeddingModel {
  name: string;
  license: string;
  host: string;
  size_bytes: number;
  state: "missing" | "downloading" | "ready";
  downloaded_bytes: number;
  problem: string | null;
}

export const listAnalyses = () => askEngine<AnalysisSummary[]>("/analyses");

export const readAnalysis = (id: string) => askEngine<Analysis>(analysisPath(id));

export const deleteAnalysis = (id: string) =>
  askEngine<void>(analysisPath(id), { method: "DELETE" });

export const runAnalysis = (cvId: string, jobId: string) =>
  askEngine<Analysis>("/analyses", { method: "POST", body: { cv_id: cvId, job_id: jobId } });

export const readEmbeddingModel = () => askEngine<EmbeddingModel>("/embedding-model");

export const downloadEmbeddingModel = () =>
  askEngine<EmbeddingModel>("/embedding-model/download", { method: "POST" });

function analysisPath(id: string): string {
  return `/analyses/${encodeURIComponent(id)}`;
}
