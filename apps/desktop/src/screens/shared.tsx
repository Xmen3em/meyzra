import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Kind, Line } from "../documents";
import { reasonOf } from "../engine";
import { libraryLink } from "../route";

export const KIND_NAMES: Record<Kind, string> = { cv: "CV", job: "job description" };

export function count(amount: number, thing: string, things = `${thing}s`): string {
  return `${amount.toLocaleString()} ${amount === 1 ? thing : things}`;
}

export function formatDate(date: string): string {
  return new Date(date).toLocaleDateString(undefined, { dateStyle: "medium" });
}

/** The heading of a screen. It takes the focus, so that a screen reader announces the change. */
export function ScreenTitle({ children }: { children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  return (
    <h2 ref={heading} tabIndex={-1}>
      {children}
    </h2>
  );
}

export function BackLink() {
  return (
    <p>
      <a href={libraryLink}>Back to your documents</a>
    </p>
  );
}

export function Problem({ reason }: { reason: string }) {
  return (
    <p role="alert" className="problem">
      {reason}
    </p>
  );
}

/** The lines of a document. A new `highlight` marks its line and brings it into view. */
export function Lines({ lines, highlight }: { lines: Line[]; highlight?: { lineId: string } }) {
  const highlighted = useRef<HTMLLIElement>(null);
  useEffect(() => {
    highlighted.current?.scrollIntoView({ block: "nearest" });
  }, [highlight]);
  return (
    <ol className="lines" aria-label="Lines">
      {lines.map((line) => {
        const isHighlighted = line.id === highlight?.lineId;
        return (
          <li
            key={line.id}
            ref={isHighlighted ? highlighted : undefined}
            aria-current={isHighlighted || undefined}
            className={line.instruction_like ? "flagged" : undefined}
          >
            {line.text}
            {line.instruction_like && (
              <span className="flag">Looks like an instruction to an AI</span>
            )}
          </li>
        );
      })}
    </ol>
  );
}

interface DeleteButtonProps<Prepared> {
  /** What is deleted, such as "CV". */
  thing: string;
  /** Finds out what else would be lost, before the question is asked. */
  prepare: () => Promise<Prepared>;
  consequence?: (prepared: Prepared) => ReactNode;
  remove: (prepared: Prepared) => Promise<void>;
}

/** Deletes something, after asking. */
export function DeleteButton<Prepared>(props: DeleteButtonProps<Prepared>) {
  const { thing, prepare, consequence, remove } = props;
  const [question, setQuestion] = useState<{ prepared: Prepared }>();
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState<string>();

  async function attempt(step: () => Promise<void>) {
    setIsBusy(true);
    setProblem(undefined);
    try {
      await step();
    } catch (error) {
      setProblem(reasonOf(error));
      setQuestion(undefined);
    }
    setIsBusy(false);
  }

  if (!question) {
    return (
      <>
        {problem && <Problem reason={problem} />}
        <button
          type="button"
          disabled={isBusy}
          onClick={() => attempt(async () => setQuestion({ prepared: await prepare() }))}
        >
          Delete
        </button>
      </>
    );
  }
  return (
    <div role="group" aria-labelledby="delete-question" className="panel">
      <div id="delete-question">
        <p>Delete this {thing} from this device? You can't undo this.</p>
        {consequence?.(question.prepared)}
      </div>
      <div className="buttons">
        <button type="button" autoFocus onClick={() => setQuestion(undefined)}>
          Keep it
        </button>
        <button
          type="button"
          className="danger"
          disabled={isBusy}
          onClick={() => attempt(() => remove(question.prepared))}
        >
          Delete this {thing}
        </button>
      </div>
    </div>
  );
}

export type Loaded<T> =
  | { name: "loading" }
  | { name: "ready"; value: T }
  | { name: "failed"; reason: string };

/** Loads something once, when the screen opens. */
export function useLoaded<T>(load: () => Promise<T>): Loaded<T> {
  const [state, setState] = useState<Loaded<T>>({ name: "loading" });
  const firstLoad = useRef(load);
  useEffect(() => {
    let isOpen = true;
    firstLoad.current().then(
      (value) => isOpen && setState({ name: "ready", value }),
      (error) => isOpen && setState({ name: "failed", reason: reasonOf(error) }),
    );
    return () => {
      isOpen = false;
    };
  }, []);
  return state;
}
