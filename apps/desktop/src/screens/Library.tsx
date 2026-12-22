import { type DocumentSummary, type Kind, listDocuments } from "../documents";
import { addLink, documentLink } from "../route";
import { count, formatDate, KIND_NAMES, Problem, ScreenTitle, useLoaded } from "./shared";

export function Library() {
  const documents = useLoaded(listDocuments);
  return (
    <>
      <ScreenTitle>Your documents</ScreenTitle>
      <p className="muted">They are stored on this device only.</p>
      {documents.name === "loading" && <p>Loading your documents…</p>}
      {documents.name === "failed" && <Problem reason={documents.reason} />}
      {documents.name === "ready" && (
        <>
          <Shelf title="CVs" kind="cv" documents={documents.value} />
          <Shelf title="Job descriptions" kind="job" documents={documents.value} />
        </>
      )}
    </>
  );
}

function Shelf(props: { title: string; kind: Kind; documents: DocumentSummary[] }) {
  const documents = props.documents.filter(({ kind }) => kind === props.kind);
  return (
    <section aria-labelledby={`shelf-${props.kind}`} className="panel">
      <h3 id={`shelf-${props.kind}`}>{props.title}</h3>
      {documents.length === 0 && <p className="muted">None yet.</p>}
      <ul className="shelf">
        {documents.map((document) => (
          <li key={document.id}>
            <a href={documentLink(document.id)}>{document.name}</a>
            <span className="muted">
              {count(document.line_count, "line")}, added {formatDate(document.added_at)}
            </span>
          </li>
        ))}
      </ul>
      <a className="action" href={addLink(props.kind)}>
        Add a {KIND_NAMES[props.kind]}
      </a>
    </section>
  );
}
