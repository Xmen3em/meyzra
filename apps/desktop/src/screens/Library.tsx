import { type AnalysisSummary, listAnalyses } from "../analyses";
import { type DocumentSummary, type Kind, listDocuments } from "../documents";
import { addLink, analysisLink, documentLink, newAnalysisLink } from "../route";
import { count, formatDate, KIND_NAMES, Problem, ScreenTitle, useLoaded } from "./shared";

export function Library() {
  const stored = useLoaded(() => Promise.all([listDocuments(), listAnalyses()]));
  return (
    <>
      <ScreenTitle>Your documents</ScreenTitle>
      <p className="muted">They are stored on this device only.</p>
      {stored.name === "loading" && <p>Loading your documents…</p>}
      {stored.name === "failed" && <Problem reason={stored.reason} />}
      {stored.name === "ready" && <Shelves documents={stored.value[0]} analyses={stored.value[1]} />}
    </>
  );
}

interface ShelvesProps {
  documents: DocumentSummary[];
  analyses: AnalysisSummary[];
}

function Shelves({ documents, analyses }: ShelvesProps) {
  const shelfOf = (kind: Kind) => ({
    items: documents
      .filter((document) => document.kind === kind)
      .map(({ id, name, line_count, added_at }) => ({
        link: documentLink(id),
        name,
        details: `${count(line_count, "line")}, added ${formatDate(added_at)}`,
      })),
    action: { link: addLink(kind), name: `Add a ${KIND_NAMES[kind]}` },
  });
  return (
    <>
      <Shelf id="cvs" title="CVs" {...shelfOf("cv")} />
      <Shelf id="jobs" title="Job descriptions" {...shelfOf("job")} />
      <Shelf
        id="analyses"
        title="Analyses"
        items={analyses.map(({ id, cv, job, requirement_count, created_at }) => ({
          link: analysisLink(id),
          name: job.name,
          details:
            `Compared with ${cv.name}, ${count(requirement_count, "requirement")}, ` +
            formatDate(created_at),
        }))}
        action={{ link: newAnalysisLink, name: "Run an analysis" }}
      />
    </>
  );
}

interface ShelfProps {
  id: string;
  title: string;
  items: { link: string; name: string; details: string }[];
  action: { link: string; name: string };
}

function Shelf({ id, title, items, action }: ShelfProps) {
  return (
    <section aria-labelledby={`shelf-${id}`} className="panel">
      <h3 id={`shelf-${id}`}>{title}</h3>
      {items.length === 0 && <p className="muted">None yet.</p>}
      <ul className="shelf">
        {items.map(({ link, name, details }) => (
          <li key={link}>
            <a href={link}>{name}</a>
            <span className="muted">{details}</span>
          </li>
        ))}
      </ul>
      <a className="action" href={action.link}>
        {action.name}
      </a>
    </section>
  );
}
