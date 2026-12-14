import { useAuth } from "../../b2bSession";
import { useEffect, useMemo, useState } from "react";
import { createPingoScreensApi } from "./api";
import { App } from "./App";
import { migrateState } from "./data/storage";
import type { AppState } from "./domain/types";
import "./pingo-screens.css";

export default function PingoScreensWorkspace({ onBack }: { onBack: () => void }) {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const api = useMemo(() => createPingoScreensApi(getToken), [getToken]);
  const [workspace, setWorkspace] = useState<AppState | null>(null);
  const [legacyState, setLegacyState] = useState<AppState | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [importing, setImporting] = useState(false);

  useEffect(() => {
    if (!isLoaded) return;
    if (!isSignedIn) {
      setWorkspace(null);
      setError("An active B2B session is required to open Pingo Screens.");
      return;
    }

    let active = true;
    setWorkspace(null);
    setError("");
    api.getWorkspace()
      .then((value) => {
        if (!active) return;
        setWorkspace(value);
        if (value.quotations.length || value.customers.length) return;
        const raw = window.localStorage.getItem("alpha-quote-studio-state-v1");
        if (!raw) return;
        try {
          const imported = migrateState(JSON.parse(raw) as AppState);
          if (imported.quotations.length || imported.customers.length) setLegacyState(imported);
        } catch {
          setError("Local Pingo data was found but could not be read. The original browser data has been left unchanged.");
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : "Could not load Pingo Screens.");
      });

    return () => {
      active = false;
    };
  }, [api, attempt, isLoaded, isSignedIn]);

  if (!isLoaded || (isSignedIn && !workspace && !error)) {
    return <div className="pingo-screens pingo-module-message">Loading Pingo Screens...</div>;
  }
  if (error) {
    return (
      <div className="pingo-screens pingo-module-message" role="alert">
        <p>{error}</p>
        <div className="pingo-module-actions">
          <button type="button" onClick={() => setAttempt((value) => value + 1)}>Retry</button>
          <button type="button" onClick={onBack}>Back to Quotations</button>
        </div>
      </div>
    );
  }
  if (!workspace) return null;
  if (legacyState) {
    return (
      <div className="pingo-screens pingo-module-message">
        <h2>Existing local Pingo data found</h2>
        <p>
          Import {legacyState.quotations.length} saved quotation(s) and {legacyState.customers.length} customer(s)
          into your authenticated PostgreSQL workspace? The browser copy will remain untouched.
        </p>
        {error ? <p role="alert">{error}</p> : null}
        <div className="pingo-module-actions">
          <button type="button" disabled={importing} onClick={() => {
            setImporting(true);
            api.saveWorkspace(legacyState)
              .then(setWorkspace)
              .then(() => setLegacyState(null))
              .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Could not import local Pingo data."))
              .finally(() => setImporting(false));
          }}>{importing ? "Importing..." : "Import local data"}</button>
          <button type="button" disabled={importing} onClick={() => setLegacyState(null)}>Continue without import</button>
          <button type="button" disabled={importing} onClick={onBack}>Back to Quotations</button>
        </div>
      </div>
    );
  }

  return (
    <div className="pingo-screens">
      <App api={api} initialState={workspace} onBack={onBack} />
    </div>
  );
}
