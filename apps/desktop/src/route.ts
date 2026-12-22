import { useSyncExternalStore } from "react";
import type { Kind } from "./documents";

export type Route =
  | { screen: "library" }
  | { screen: "add"; kind: Kind }
  | { screen: "document"; id: string };

export const libraryLink = "#/";
export const addLink = (kind: Kind) => `#/add/${kind}`;
export const documentLink = (id: string) => `#/documents/${encodeURIComponent(id)}`;

export function goTo(link: string) {
  window.location.hash = link;
}

/** The current screen, kept in the address so that links and the Back key work. */
export function useRoute(): Route {
  return parse(useSyncExternalStore(subscribe, () => window.location.hash));
}

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

function parse(hash: string): Route {
  const [, screen, value] = hash.split("/");
  if (screen === "add" && (value === "cv" || value === "job")) return { screen, kind: value };
  if (screen === "documents" && value) return { screen: "document", id: decodeURIComponent(value) };
  return { screen: "library" };
}
