import { type FormEvent, useEffect, useState } from "react";
import {
  downloadEmbeddingModel,
  type EmbeddingModel,
  readEmbeddingModel,
  runAnalysis,
} from "../analyses";
import { type DocumentSummary, type Kind, listDocuments } from "../documents";
import { reasonOf } from "../engine";
import { addLink, analysisLink, goTo } from "../route";
import { BackLink, KIND_NAMES, Problem, ScreenTitle, useLoaded } from "./shared";

const PROGRESS_INTERVAL = 500;

export function NewAnalysis() {
  const loaded = useLoaded(() => Promise.all([listDocuments(), readEmbeddingModel()]));
  return (
    <>
      <BackLink />
      <ScreenTitle>Run an analysis</ScreenTitle>
      <p className="muted">
        Meyzra splits the job description into requirements and shows the lines of your CV that are
        most similar to each one.
      </p>
      <p className="notice">
        <strong>Similarity only.</strong> Similar lines are related, but they don't prove a match. So
        Meyzra won't say whether your CV covers a requirement.
      </p>
      {loaded.name === "loading" && <p>Loading your documents…</p>}
      {loaded.name === "failed" && <Problem reason={loaded.reason} />}
      {loaded.name === "ready" && <Setup documents={loaded.value[0]} model={loaded.value[1]} />}
    </>
  );
}

function Setup(props: { documents: DocumentSummary[]; model: EmbeddingModel }) {
  const [model, setModel] = useState(props.model);
  const ofKind = (kind: Kind) => props.documents.filter((document) => document.kind === kind);
  const [cvs, jobs] = [ofKind("cv"), ofKind("job")];
  if (cvs.length === 0 || jobs.length === 0) {
    return (
      <section className="panel">
        <p>An analysis needs a CV and a job description.</p>
        <div className="buttons">
          {cvs.length === 0 && <AddLink kind="cv" />}
          {jobs.length === 0 && <AddLink kind="job" />}
        </div>
      </section>
    );
  }
  return (
    <>
      {model.state !== "ready" && <ModelDownload model={model} onChange={setModel} />}
      <Choice cvs={cvs} jobs={jobs} model={model} onModelChange={setModel} />
    </>
  );
}

function AddLink({ kind }: { kind: Kind }) {
  return (
    <a className="action" href={addLink(kind)}>
      Add a {KIND_NAMES[kind]}
    </a>
  );
}

interface ModelDownloadProps {
  model: EmbeddingModel;
  onChange: (model: EmbeddingModel) => void;
}

function ModelDownload({ model, onChange }: ModelDownloadProps) {
  const [problem, setProblem] = useState<string>();
  const isDownloading = model.state === "downloading";
  const size = megabytes(model.size_bytes);

  async function update(request: Promise<EmbeddingModel>) {
    try {
      onChange(await request);
      setProblem(undefined);
    } catch (error) {
      setProblem(reasonOf(error));
    }
  }

  // Asks again after each answer, or after a failure to get one, for as long as it takes.
  useEffect(() => {
    if (!isDownloading) return;
    const timer = setTimeout(() => void update(readEmbeddingModel()), PROGRESS_INTERVAL);
    return () => clearTimeout(timer);
  }, [model, problem]);

  const reason = problem ?? model.problem;
  return (
    <section aria-labelledby="download-title" className="panel">
      <h3 id="download-title">One download first</h3>
      <p>
        To compare lines, Meyzra needs a small embedding model: {model.name}, {size} MB, under the{" "}
        {model.license} license. It comes from {model.host} and is checked after the download.
      </p>
      <p>
        You only need it once. After that, analyses work without the internet. Nothing from your
        documents is sent.
      </p>
      {reason && <Problem reason={reason} />}
      {isDownloading ? (
        <>
          <progress
            aria-label="Download"
            max={model.size_bytes}
            value={model.downloaded_bytes}
          />
          <p className="muted">
            {megabytes(model.downloaded_bytes)} of {size} MB
          </p>
        </>
      ) : (
        <button type="button" onClick={() => void update(downloadEmbeddingModel())}>
          Download {size} MB
        </button>
      )}
      <p role="status">{isDownloading && "Downloading the model…"}</p>
    </section>
  );
}

function megabytes(bytes: number): string {
  return Math.round(bytes / 1_000_000).toLocaleString();
}

interface ChoiceProps {
  cvs: DocumentSummary[];
  jobs: DocumentSummary[];
  model: EmbeddingModel;
  onModelChange: (model: EmbeddingModel) => void;
}

function Choice({ cvs, jobs, model, onModelChange }: ChoiceProps) {
  const [cvId, setCvId] = useState(cvs[0].id);
  const [jobId, setJobId] = useState(jobs[0].id);
  const [isRunning, setIsRunning] = useState(false);
  const [problem, setProblem] = useState<string>();

  async function run(event: FormEvent) {
    event.preventDefault();
    setIsRunning(true);
    setProblem(undefined);
    try {
      goTo(analysisLink((await runAnalysis(cvId, jobId)).id));
    } catch (error) {
      setProblem(reasonOf(error));
      setIsRunning(false);
      // The engine removes a damaged model, which then has to be downloaded again.
      await readEmbeddingModel().then(onModelChange, () => {});
    }
  }

  return (
    <>
      {problem && <Problem reason={problem} />}
      <form className="panel" onSubmit={run}>
        <Picker id="cv" label="CV" documents={cvs} value={cvId} onChange={setCvId} />
        <Picker
          id="job"
          label="Job description"
          documents={jobs}
          value={jobId}
          onChange={setJobId}
        />
        <button type="submit" disabled={isRunning || model.state !== "ready"}>
          Run analysis
        </button>
      </form>
      <p role="status">{isRunning && "Comparing the lines…"}</p>
    </>
  );
}

interface PickerProps {
  id: string;
  label: string;
  documents: DocumentSummary[];
  value: string;
  onChange: (id: string) => void;
}

function Picker({ id, label, documents, value, onChange }: PickerProps) {
  return (
    <>
      <label htmlFor={id}>{label}</label>
      <select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
        {documents.map((document) => (
          <option key={document.id} value={document.id}>
            {document.name}
          </option>
        ))}
      </select>
    </>
  );
}
