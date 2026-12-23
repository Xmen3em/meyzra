import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Kind } from "../documents";
import { reasonOf } from "../engine";
import { libraryLink } from "../route";

export const KIND_NAMES: Record<Kind, string> = { cv: "CV", job: "job description" };

export function count(amount: number, thing: string): string {
  return `${amount.toLocaleString()} ${thing}${amount === 1 ? "" : "s"}`;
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
