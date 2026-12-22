import { useState } from "react";
import { deleteDocument, type Document, readDocument } from "../documents";
import { reasonOf } from "../engine";
import { goTo, libraryLink } from "../route";
import {
  BackLink,
  count,
  formatDate,
  KIND_NAMES,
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
      <ol className="lines panel" aria-label="Lines">
        {document.lines.map((line) => (
          <li key={line.id} className={line.instruction_like ? "flagged" : undefined}>
            {line.text}
            {line.instruction_like && (
              <span className="flag">Looks like an instruction to an AI</span>
            )}
          </li>
        ))}
      </ol>
      <DeleteDocument document={document} />
    </>
  );
}

function DeleteDocument({ document }: { document: Document }) {
  const [step, setStep] = useState<"idle" | "confirming" | "deleting">("idle");
  const [problem, setProblem] = useState<string>();

  async function confirm() {
    setStep("deleting");
    try {
      await deleteDocument(document.id);
      goTo(libraryLink);
    } catch (error) {
      setProblem(reasonOf(error));
      setStep("idle");
    }
  }

  if (step === "idle") {
    return (
      <>
        {problem && <Problem reason={problem} />}
        <button type="button" onClick={() => setStep("confirming")}>
          Delete
        </button>
      </>
    );
  }
  return (
    <div role="group" aria-labelledby="delete-question" className="panel">
      <p id="delete-question">
        Delete this {KIND_NAMES[document.kind]} from this device? You can't undo this.
      </p>
      <div className="buttons">
        <button type="button" autoFocus onClick={() => setStep("idle")}>
          Keep it
        </button>
        <button type="button" className="danger" disabled={step === "deleting"} onClick={confirm}>
          Delete this {KIND_NAMES[document.kind]}
        </button>
      </div>
    </div>
  );
}
