import { useEffect, useState } from "react";
import { api, empty, library, user } from "./api";
import type { Movie, Entry, State } from "./api";

export function useLibrary(onRerank: () => void, onHide: () => void) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, notify] = useState("");

  const state = (m: Movie): State =>
    entries.find((e) => e.id === m.id) ?? empty;

  useEffect(() => {
    const controller = new AbortController();
    library(controller.signal)
      .then((data) => {
        setEntries(data);
        setBusy(false);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError("Could not load your library. Check the API and reload.");
      });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    const timer = setTimeout(() => notify(""), 2300);
    return () => clearTimeout(timer);
  }, [notice]);
  async function change(m: Movie, patch: Partial<State>, message: string) {
    if (busy) return;
    setBusy(true);
    setError("");
    const next = { ...state(m), ...patch };
    const { liked, saved, dismissed, score } = next;
    try {
      if (patch.score) await api(user + "/ratings/" + m.id, { score });
      else
        await api(user + "/preferences/" + m.id, { liked, saved, dismissed });
      setEntries((prev) => [
        ...prev.filter((e) => e.id !== m.id),
        { ...m, ...next },
      ]);
      if (patch.saved === undefined) {
        onRerank();
      }
      if (patch.dismissed) onHide();
      notify(message);
    } catch {
      setError("Change failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }
  return { entries, busy, error, notice, state, change };
}
