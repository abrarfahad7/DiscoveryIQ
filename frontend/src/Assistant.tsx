import { useEffect, useRef, useState } from "react";
import { api, title, type Movie } from "./api";

export type Result = {
  reply: string;
  items: (Movie & { score: number | null })[];
};
export type Answer = Result | "pending" | undefined;
export function Assistant({
  open,
  answer,
  change,
}: {
  open: (movie: Movie) => void;
  answer: Answer;
  change: (answer: Answer) => void;
}) {
  const [history, setHistory] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  const busy = answer === "pending";
  const result = busy ? undefined : answer;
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
          const ctrl = new AbortController();
          request.current = ctrl;
          change("pending");
          setFailed(false);
          try {
            const next = await api<Result>(
              "/assistant",
              { text: turns.join("\n") },
              ctrl.signal,
            );
            if (ctrl.signal.aborted) return;
            change(next);
            setHistory(turns);
            setQuery("");
          } catch {
            if (ctrl.signal.aborted) return;
            change(undefined);
            setFailed(true);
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
            change(undefined);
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
