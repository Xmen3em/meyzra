import { type ChangeEvent, type FormEvent, useState } from "react";
import { addCvFile, addPastedText, type Document, type Kind } from "../documents";
import { reasonOf } from "../engine";
import { documentLink, goTo } from "../route";
import { BackLink, KIND_NAMES, Problem, ScreenTitle } from "./shared";

const TEXT_LABELS: Record<Kind, string> = { cv: "CV text", job: "Job description text" };

export function AddDocument({ kind }: { kind: Kind }) {
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [isAdding, setIsAdding] = useState(false);
  const [problem, setProblem] = useState<string>();

  async function add(document: Promise<Document>) {
    setIsAdding(true);
    setProblem(undefined);
    try {
      goTo(documentLink((await document).id));
    } catch (error) {
      setProblem(reasonOf(error));
      setIsAdding(false);
    }
  }

  function addFile({ currentTarget }: ChangeEvent<HTMLInputElement>) {
    const file = currentTarget.files?.[0];
    if (file) void add(addCvFile(file));
    // Lets the same file be chosen again after it was changed.
    currentTarget.value = "";
  }

  function addText(event: FormEvent) {
    event.preventDefault();
    void add(addPastedText(kind, text, name));
  }

  return (
    <>
      <BackLink />
      <ScreenTitle>Add a {KIND_NAMES[kind]}</ScreenTitle>
      {problem && <Problem reason={problem} />}
      {kind === "cv" && (
        <section className="panel">
          <label htmlFor="file">PDF or Word file</label>
          <input id="file" type="file" accept=".pdf,.docx" disabled={isAdding} onChange={addFile} />
        </section>
      )}
      {/* Without autoComplete="off", WebView2 keeps its own copy of the text, which outlives a
          deleted document. */}
      <form className="panel" autoComplete="off" onSubmit={addText}>
        <label htmlFor="text">{TEXT_LABELS[kind]}</label>
        <p className="muted" id="text-hint">
          {kind === "cv"
            ? "Or copy the text of your CV and paste it here."
            : "Copy the job description and paste it here. Meyzra doesn't open links."}
        </p>
        <textarea
          id="text"
          aria-describedby="text-hint"
          autoComplete="off"
          rows={12}
          required
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <label htmlFor="name">Name (optional)</label>
        <input
          id="name"
          type="text"
          autoComplete="off"
          maxLength={80}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <button type="submit" disabled={isAdding}>
          Add {KIND_NAMES[kind]}
        </button>
      </form>
      <p role="status">{isAdding && "Reading the text…"}</p>
    </>
  );
}
