import { useState } from "react";
import { api, title, type Movie } from "./api";

type Result = { reply: string; items: (Movie & { score: number | null })[] };
export function Assistant({ open }: { open: (movie: Movie) => void }) {
  const [history, setHistory] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<Result>();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  return (
    <section className="experiment">
      <h3>Ask DiscoverIQ</h3>
      <p>
        Try “funny adventures after 2010”, then “above 7”. Scores use TMDB out
        of 10.
      </p>
      {history.map((h, i) => (
        <p key={i}>You · {h}</p>
      ))}
      <form
        className="tools"
        onSubmit={async (e) => {
          e.preventDefault();
          if (!query.trim() || busy) return;
          const turns = [...history, query.trim()].slice(-4);
          setBusy(true);
          setFailed(false);
          try {
            setResult(
              await api<Result>("/assistant", { text: turns.join("\n") }),
            );
            setHistory(turns);
            setQuery("");
          } catch {
            setFailed(true);
          } finally {
            setBusy(false);
          }
        }}
      >
        <input
          aria-label="Ask DiscoverIQ"
          style={{ flex: "1 1 220px", minWidth: 0 }}
          disabled={busy}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          maxLength={140}
          placeholder="What are you in the mood for?"
        />
        <button disabled={busy || !query.trim()}>Ask</button>
        <button
          type="button"
          disabled={busy}
          onClick={() => {
            setHistory([]);
            setResult(undefined);
            setQuery("");
            setFailed(false);
          }}
        >
          Reset
        </button>
      </form>
      <p role="status">
        {busy
          ? "Searching your catalog…"
          : failed
            ? "Local assistant unavailable. Try title search."
            : result?.reply}
      </p>
      {!busy && (
        <div className="tools">
          {result?.items.map((m) => (
            <button key={m.id} onClick={() => open(m)}>
              {title(m)} {m.score != null ? " · " + m.score.toFixed(1) : ""}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
