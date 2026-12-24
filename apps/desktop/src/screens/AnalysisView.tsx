import { useState } from "react";
import { type Analysis, deleteAnalysis, readAnalysis, type Requirement } from "../analyses";
import { type Document, type Line, readDocument } from "../documents";
import { documentLink, goTo, libraryLink } from "../route";
import {
  BackLink,
  count,
  DeleteButton,
  formatDate,
  Lines,
  Problem,
  ScreenTitle,
  useLoaded,
} from "./shared";

export function AnalysisView({ id }: { id: string }) {
  const loaded = useLoaded(async () => {
    const analysis = await readAnalysis(id);
    return { analysis, cv: await readDocument(analysis.cv.id) };
  });
  return (
    <>
      <BackLink />
      {loaded.name === "loading" && <p>Loading the analysis…</p>}
      {loaded.name === "failed" && <Problem reason={loaded.reason} />}
      {loaded.name === "ready" && <Review {...loaded.value} />}
    </>
  );
}

/** Shows a finished analysis. It needs nothing but the analysis and the CV it was made from. */
export function Review({ analysis, cv }: { analysis: Analysis; cv: Document }) {
  const [highlight, setHighlight] = useState<{ lineId: string }>();
  const lines = new Map(cv.lines.map((line) => [line.id, line]));
  return (
    <>
      <ScreenTitle>{analysis.job.name}</ScreenTitle>
      <p className="muted">
        {count(analysis.requirement_count, "requirement")} from{" "}
        <a href={documentLink(analysis.job.id)}>this job description</a>, compared with{" "}
        <a href={documentLink(cv.id)}>{cv.name}</a> on {formatDate(analysis.created_at)}.
      </p>
      <p className="notice">
        <strong>Similarity only.</strong> The lines below are related to each requirement because
        they are similar to it. That doesn't prove a match, so coverage stays unknown. Select a line
        to see it in your CV.
      </p>
      <div className="review">
        <ol className="requirements" aria-label="Requirements">
          {analysis.requirements.map((requirement) => (
            <li key={requirement.id} className="panel">
              <RequirementCard
                requirement={requirement}
                related={requirement.related_line_ids.flatMap((id) => lines.get(id) ?? [])}
                highlightedId={highlight?.lineId}
                onSelect={(lineId) => setHighlight({ lineId })}
              />
            </li>
          ))}
        </ol>
        {/* It scrolls by itself, so the keyboard has to be able to reach it. */}
        <section className="cv panel" aria-labelledby="cv-title" tabIndex={0}>
          <h3 id="cv-title">Your CV</h3>
          <Lines lines={cv.lines} highlight={highlight} />
        </section>
      </div>
      <DeleteButton
        thing="analysis"
        prepare={async () => {}}
        remove={async () => {
          await deleteAnalysis(analysis.id);
          goTo(libraryLink);
        }}
      />
    </>
  );
}

const COVERAGE_NAMES: Record<Requirement["coverage"], string> = { unknown: "Unknown" };

interface RequirementCardProps {
  requirement: Requirement;
  related: Line[];
  highlightedId?: string;
  onSelect: (lineId: string) => void;
}

function RequirementCard({ requirement, related, highlightedId, onSelect }: RequirementCardProps) {
  const titleId = `related-${requirement.id}`;
  return (
    <>
      <p className="requirement">{requirement.text}</p>
      <p className="muted">Coverage: {COVERAGE_NAMES[requirement.coverage]}</p>
      <p className="muted" id={titleId}>
        {related.length === 0 ? "No related lines were found in your CV." : "Related lines"}
      </p>
      <ul className="related" aria-labelledby={titleId}>
        {related.map((line) => (
          <li key={line.id}>
            <button
              type="button"
              aria-pressed={line.id === highlightedId}
              onClick={() => onSelect(line.id)}
            >
              {line.text}
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}
