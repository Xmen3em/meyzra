import { useCallback, useEffect, useState } from "react";
import { connectToEngine } from "./engine";

type EngineState =
  | { name: "starting" }
  | { name: "connected"; version: string }
  | { name: "failed"; reason: string };

export function App() {
  const [engine, setEngine] = useState<EngineState>({ name: "starting" });

  const connect = useCallback(async (restart: boolean) => {
    setEngine({ name: "starting" });
    try {
      const { version } = await connectToEngine(restart);
      setEngine({ name: "connected", version });
    } catch (error) {
      setEngine({ name: "failed", reason: error instanceof Error ? error.message : String(error) });
    }
  }, []);

  useEffect(() => {
    void connect(false);
  }, [connect]);

  return (
    <main>
      <h1>Meyzra</h1>
      <section className={`engine engine-${engine.name}`} aria-live="polite">
        {engine.name === "starting" && <h2>Starting the engine…</h2>}
        {engine.name === "connected" && (
          <>
            <h2>Engine connected</h2>
            <p>Version {engine.version}</p>
          </>
        )}
        {engine.name === "failed" && (
          <>
            <h2>The engine didn't start</h2>
            <p>{engine.reason}</p>
            <button type="button" onClick={() => void connect(true)}>
              Try again
            </button>
          </>
        )}
      </section>
    </main>
  );
}
