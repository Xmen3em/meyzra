import { type AnalysisSummary, listAnalyses } from "../analyses";
import { deleteDocument, type Document, readDocument } from "../documents";
import { goTo, libraryLink } from "../route";
import {
  BackLink,
  count,
  DeleteButton,
  formatDate,
  KIND_NAMES,
  Lines,
  Problem,
  ScreenTitle,
  useLoaded,
} from "./shared";

export function DocumentView({ id }: { id: string }) {
  const document = useLoaded(() => readDocument(id));
  return (
    <>
      <BackLink />
      {document.name === "loading" && <p>Loading the document…</p>}
      {document.name === "failed" && <Problem reason={document.reason} />}
      {document.name === "ready" && <Contents document={document.value} />}
    </>
  );
}

function Contents({ document }: { document: Document }) {
  const flagged = document.lines.filter((line) => line.instruction_like).length;
  const hidden = document.hidden_characters_removed;
  return (
    <>
      <ScreenTitle>{document.name}</ScreenTitle>
      <p className="muted">
        This is the text Meyzra read from your {KIND_NAMES[document.kind]}:{" "}
        {count(document.line_count, "line")}, added {formatDate(document.added_at)}.
      </p>
      {flagged > 0 && (
        <p className="notice">
          {flagged === 1
            ? "1 line looks like an instruction to an AI. It is marked below."
            : `${count(flagged, "line")} look like instructions to an AI. They are marked below.`}{" "}
          Meyzra treats every line as text and never follows it.
        </p>
      )}
      {hidden > 0 && (
        <p className="notice">
          {count(hidden, "hidden character")} {hidden === 1 ? "was" : "were"} removed.
        </p>
      )}
      <div className="panel">
        <Lines lines={document.lines} />
      </div>
      <DeleteDocument document={document} />
    </>
  );
}

function DeleteDocument({ document }: { document: Document }) {
  const kind = KIND_NAMES[document.kind];
  return (
    <DeleteButton
      thing={kind}
      prepare={async () =>
        (await listAnalyses()).filter(({ cv, job }) => [cv.id, job.id].includes(document.id))
      }
      consequence={(analyses) => analyses.length > 0 && <LostAnalyses analyses={analyses} />}
      remove={async (analyses) => {
        await deleteDocument(document.id, analyses.length > 0);
        goTo(libraryLink);
      }}
    />
  );
}

function LostAnalyses({ analyses }: { analyses: AnalysisSummary[] }) {
  return (
    <>
      <p>
        {analyses.length === 1
          ? "1 analysis uses it and will be deleted too:"
          : `${count(analyses.length, "analysis", "analyses")} use it and will be deleted too:`}
      </p>
      <ul>
        {analyses.map(({ id, cv, job, created_at }) => (
          <li key={id}>
            {job.name}, compared with {cv.name} on {formatDate(created_at)}
          </li>
        ))}
      </ul>
    </>
  );
}
