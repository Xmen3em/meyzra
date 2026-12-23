import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { clearMocks, mockIPC } from "@tauri-apps/api/mocks";
import { fetch } from "@tauri-apps/plugin-http";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";

// The two outer edges: the shell's commands, and the HTTP request to the engine.
vi.mock("@tauri-apps/plugin-http", () => ({ fetch: vi.fn() }));

const token = "a".repeat(64);
let startEngine: (restart: boolean) => unknown;

beforeEach(() => {
  startEngine = () => ({ port: 50123, token });
  mockIPC((command, payload) => {
    if (command === "connect_engine") {
      return startEngine((payload as { restart: boolean }).restart);
    }
  });
  vi.mocked(fetch).mockImplementation(async (url, options) => {
    const authorized = new Headers(options?.headers).get("Authorization") === `Bearer ${token}`;
    if (url !== "http://127.0.0.1:50123/health" || !authorized) {
      return new Response(null, { status: 401 });
    }
    return Response.json({ status: "ok", version: "9.8.7" });
  });
});

afterEach(() => {
  cleanup();
  clearMocks();
});

test("shows that the engine is starting, then connected with its version", async () => {
  render(<App />);

  expect(screen.getByText("Starting the engine…")).toBeTruthy();
  expect(await screen.findByText("Engine connected")).toBeTruthy();
  expect(screen.getByText("Version 9.8.7")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});

test("shows what went wrong when the engine does not start", async () => {
  startEngine = () => {
    throw "The engine file is missing.";
  };

  render(<App />);

  expect(await screen.findByText("The engine didn't start")).toBeTruthy();
  expect(screen.getByText("The engine file is missing.")).toBeTruthy();
});

test("connects after a retry, which asks the shell for a new engine", async () => {
  // Like the shell, it returns the running engine without a restart, once there is one.
  let isRunning = false;
  startEngine = (restart) => {
    if (!restart && !isRunning) throw "The engine file is missing.";
    isRunning = true;
    return { port: 50123, token };
  };
  render(<App />);

  fireEvent.click(await screen.findByRole("button", { name: "Try again" }));

  expect(await screen.findByText("Engine connected")).toBeTruthy();
  await waitFor(() => expect(screen.queryByText("Loading your documents…")).toBeNull());
  expect(screen.queryByText("The engine file is missing.")).toBeNull();
});

test("offers a retry when the engine refuses the health check", async () => {
  vi.mocked(fetch).mockResolvedValue(new Response(null, { status: 401 }));

  render(<App />);

  expect(await screen.findByRole("button", { name: "Try again" })).toBeTruthy();
  expect(screen.queryByText("Engine connected")).toBeNull();
});
