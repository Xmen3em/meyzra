import { useCallback, useEffect, useState } from "react";
import { connectToEngine, reasonOf } from "./engine";
import { useRoute } from "./route";
import { AddDocument } from "./screens/AddDocument";
import { AnalysisView } from "./screens/AnalysisView";
import { DocumentView } from "./screens/DocumentView";
import { Library } from "./screens/Library";
import { NewAnalysis } from "./screens/NewAnalysis";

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
      setEngine({ name: "failed", reason: reasonOf(error) });
    }
  }, []);

  useEffect(() => {
    void connect(false);
  }, [connect]);

  return (
    <main>
      <h1>Meyzra</h1>
      <section className={`engine engine-${engine.name}`} aria-live="polite">
        {engine.name === "starting" && <p className="state">Starting the engine…</p>}
        {engine.name === "connected" && (
          <>
            <p className="state">Engine connected</p>
            <p>Version {engine.version}</p>
          </>
        )}
        {engine.name === "failed" && (
          <>
            <p className="state">The engine didn't start</p>
            <p>{engine.reason}</p>
            <button type="button" onClick={() => void connect(true)}>
              Try again
            </button>
          </>
        )}
      </section>
      {engine.name === "connected" && <Screen />}
    </main>
  );
}

function Screen() {
  const route = useRoute();
  // The keys make each document and each form start afresh, instead of reusing the last one.
  if (route.screen === "add") return <AddDocument key={route.kind} kind={route.kind} />;
  if (route.screen === "document") return <DocumentView key={route.id} id={route.id} />;
  if (route.screen === "new-analysis") return <NewAnalysis />;
  if (route.screen === "analysis") return <AnalysisView key={route.id} id={route.id} />;
  return <Library />;
}
