import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { clearMocks } from "@tauri-apps/api/mocks";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Analysis } from "./analyses";
import { App } from "./App";
import type { Document } from "./documents";
import recording from "./test/recorded-similarity-analysis.json";
import { engine, startStandInEngine, store, storeAnalysis } from "./test/stand-in-engine";

vi.mock("@tauri-apps/plugin-http", () => ({ fetch: vi.fn() }));

// Browsers return a promise, which React must not take for a clean-up function.
const scrollIntoView = vi.fn(async () => {});

beforeEach(() => {
  startStandInEngine();
  // jsdom has no layout, so it doesn't have this either.
  Element.prototype.scrollIntoView = scrollIntoView;
  scrollIntoView.mockClear();
});

afterEach(() => {
  cleanup();
  clearMocks();
  vi.useRealTimers();
});

function open(address: string) {
  window.location.hash = address;
  render(<App />);
}

async function openRecording() {
  engine.documents = [recording.cv as Document];
  engine.analyses = [recording.analysis as Analysis];
  open("#/analyses/recorded-analysis");
  await screen.findByRole("heading", { name: "Data Engineer, Sample Parcels" });
}

function requirement(text: string) {
  const list = screen.getByRole("list", { name: "Requirements" });
  return within(within(list).getByText(text).closest("li")!);
}

const highlightedLines = () =>
  within(screen.getByRole("region", { name: "Your CV" }))
    .getAllByRole("listitem")
    .filter((line) => line.getAttribute("aria-current") === "true")
    .map((line) => line.textContent);

test("shows the related CV lines of every requirement in the engine's order", async () => {
  await openRecording();

  const textOf = new Map(recording.cv.lines.map(({ id, text }) => [id, text]));
  expect(recording.analysis.requirements).toHaveLength(8);
  for (const { text, related_line_ids } of recording.analysis.requirements) {
    const buttons = requirement(text).getAllByRole("button");
    expect(buttons.map((button) => button.textContent)).toEqual(
      related_line_ids.map((id) => textOf.get(id)),
    );
  }
});

test("is labelled as similarity only, with unknown coverage and no other verdict", async () => {
  await openRecording();

  expect(screen.getByText("Similarity only.")).toBeTruthy();
  expect(screen.getAllByText("Coverage: Unknown")).toHaveLength(8);
  expect(screen.getAllByText("Related lines")).toHaveLength(8);
  expect(document.body.textContent).not.toMatch(/covered|partial|\bgap|evidence|score|\d\s?% match/i);
});

test("a related line is highlighted in the CV, one at a time", async () => {
  await openRecording();
  expect(highlightedLines()).toEqual([]);
  const mentoring = "Mentored two junior colleagues through their first year.";
  const french = "Spoken languages: English, French (B2)";

  const button = requirement("Coach less experienced team members").getByRole("button", {
    name: mentoring,
  });
  fireEvent.click(button);

  expect(highlightedLines()).toEqual([mentoring]);
  expect(button.getAttribute("aria-pressed")).toBe("true");
  expect(scrollIntoView.mock.contexts).toEqual([
    screen.getByRole("region", { name: "Your CV" }).querySelector("[aria-current]"),
  ]);

  fireEvent.click(
    requirement("French at working level").getByRole("button", { name: french }),
  );

  expect(highlightedLines()).toEqual([french]);
  expect(button.getAttribute("aria-pressed")).toBe("false");

  // Again, because the person may have scrolled away.
  fireEvent.click(
    requirement("French at working level").getByRole("button", { name: french }),
  );
  expect(scrollIntoView).toHaveBeenCalledTimes(3);
});

test("says so when a requirement has no related lines", async () => {
  const analysis = storeAnalysis(store("cv", "My CV", ["Python"]), store("job", "Job", ["日本語"]));
  analysis.requirements[0].related_line_ids = [];

  open("#/analyses/analysis-1");

  expect(await screen.findByText("No related lines were found in your CV.")).toBeTruthy();
});

test("lists past analyses, which open again", async () => {
  storeAnalysis(store("cv", "My CV", ["Python"]), store("job", "Example Freight", ["SQL"]));
  open("#/");

  const shelf = within(await screen.findByRole("region", { name: "Analyses" }));
  expect(shelf.getByText(/Compared with My CV, 1 requirement,/)).toBeTruthy();
  fireEvent.click(shelf.getByRole("link", { name: "Example Freight" }));

  expect(await screen.findByText("Similarity only.")).toBeTruthy();
});

test("runs an analysis of the chosen documents and shows it", async () => {
  const cv = store("cv", "Older CV", ["Python"]);
  store("cv", "Newer CV", ["Excel"]);
  const job = store("job", "Example Freight", ["SQL"]);
  open("#/");
  fireEvent.click(await screen.findByRole("link", { name: "Run an analysis" }));

  fireEvent.change(await screen.findByLabelText("CV"), { target: { value: cv.id } });
  fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));

  expect(await screen.findByRole("heading", { name: "Example Freight" })).toBeTruthy();
  expect(engine.requests).toContainEqual({
    method: "POST",
    path: "/analyses",
    body: { cv_id: cv.id, job_id: job.id },
  });
  expect(screen.queryByText("One download first")).toBeNull();
});

test("asks for the document that is missing", async () => {
  store("cv", "My CV", ["Python"]);

  open("#/new-analysis");

  expect(await screen.findByText("An analysis needs a CV and a job description.")).toBeTruthy();
  expect(screen.getByRole("link", { name: "Add a job description" })).toBeTruthy();
  expect(screen.queryByRole("link", { name: "Add a CV" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Run analysis" })).toBeNull();
});

const runButton = () => screen.getByRole<HTMLButtonElement>("button", { name: "Run analysis" });

test("downloads the model only after the person agrees, and shows size and progress", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  store("cv", "My CV", ["Python"]);
  store("job", "Example Freight", ["SQL"]);
  engine.model = { ...engine.model, state: "missing", downloaded_bytes: 0 };
  open("#/new-analysis");

  const agree = await screen.findByRole("button", { name: "Download 31 MB" });
  expect(screen.getByText(/blink-8M, 31 MB, under the MIT license/)).toBeTruthy();
  expect(screen.getByText(/It comes from huggingface\.co/)).toBeTruthy();
  expect(runButton().disabled).toBe(true);
  await vi.advanceTimersByTimeAsync(5000);
  expect(engine.requests.filter(({ method }) => method === "POST")).toEqual([]);

  fireEvent.click(agree);
  const progress = await screen.findByRole<HTMLProgressElement>("progressbar");
  expect(screen.getByText("0 of 31 MB")).toBeTruthy();
  expect(screen.getByText("Downloading the model…")).toBeTruthy();

  engine.model = { ...engine.model, downloaded_bytes: 12_000_000 };
  await vi.advanceTimersByTimeAsync(1000);
  expect(await screen.findByText("12 of 31 MB")).toBeTruthy();
  expect(progress.value).toBe(12_000_000);
  expect(runButton().disabled).toBe(true);

  engine.model = { ...engine.model, state: "ready" };
  await vi.advanceTimersByTimeAsync(1000);
  await waitFor(() => expect(runButton().disabled).toBe(false));
  expect(screen.queryByText("One download first")).toBeNull();
});

test("a failed download says why and can be tried again", async () => {
  store("cv", "My CV", ["Python"]);
  store("job", "Example Freight", ["SQL"]);
  const problem = "The download didn't finish.";
  engine.model = { ...engine.model, state: "missing", downloaded_bytes: 0, problem };
  open("#/new-analysis");

  expect((await screen.findByRole("alert")).textContent).toBe(problem);
  fireEvent.click(screen.getByRole("button", { name: "Download 31 MB" }));

  expect(await screen.findByRole("progressbar")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("offers the download again when the engine finds the model damaged", async () => {
  store("cv", "My CV", ["Python"]);
  store("job", "Example Freight", ["SQL"]);
  open("#/new-analysis");
  await screen.findByRole("button", { name: "Run analysis" });
  engine.model = { ...engine.model, state: "missing", downloaded_bytes: 0 };

  fireEvent.click(runButton());

  expect((await screen.findByRole("alert")).textContent).toBe("Download the model first.");
  expect(await screen.findByRole("button", { name: "Download 31 MB" })).toBeTruthy();
});

test("deletes an analysis only after a confirmation, and keeps its documents", async () => {
  storeAnalysis(store("cv", "My CV", ["Python"]), store("job", "Example Freight", ["SQL"]));
  open("#/analyses/analysis-1");

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));
  const confirm = await screen.findByRole("button", { name: "Delete this analysis" });
  expect(engine.analyses).toHaveLength(1);
  fireEvent.click(confirm);

  await waitFor(() => expect(engine.analyses).toEqual([]));
  expect(engine.documents).toHaveLength(2);
  expect(await screen.findByRole("link", { name: "Run an analysis" })).toBeTruthy();
});

test("names the analyses that a document takes with it before deleting them", async () => {
  const [cv, other] = [store("cv", "My CV", ["Python"]), store("cv", "Other CV", ["Go"])];
  const job = store("job", "Example Freight", ["SQL"]);
  storeAnalysis(cv, job);
  storeAnalysis(cv, store("job", "Sample Retail", ["Excel"]));
  const unrelated = storeAnalysis(other, job);
  open(`#/documents/${cv.id}`);

  fireEvent.click(await screen.findByRole("button", { name: "Delete" }));

  const question = await screen.findByRole("group");
  expect(question.textContent).toContain("2 analyses use it and will be deleted too");
  const lost = within(question).getAllByRole("listitem");
  expect(lost.map((item) => item.textContent)).toEqual([
    expect.stringContaining("Sample Retail, compared with My CV"),
    expect.stringContaining("Example Freight, compared with My CV"),
  ]);
  expect(engine.analyses).toHaveLength(3);
  fireEvent.click(within(question).getByRole("button", { name: "Delete this CV" }));

  await waitFor(() => expect(engine.analyses).toEqual([unrelated]));
  expect(engine.documents.map(({ name }) => name)).not.toContain("My CV");
});
