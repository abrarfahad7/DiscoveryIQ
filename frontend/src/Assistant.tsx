import { useEffect, useRef, useState } from "react";
import { api, title, type Movie } from "./api";

export type Result = {
  reply: string;
  related?: string[];
  items: (Movie & { score: number | null })[];
};
export type Answer = Result | "pending" | undefined;
export function Assistant({
  open,
  answer,
  change,
  kind,
  chooseKind,
}: {
  kind: string;
  chooseKind: (kind: string) => void;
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

  async function ask(turns: string[], format: string) {
    request.current?.abort();
    const ctrl = new AbortController();
    request.current = ctrl;
    change("pending");
    setFailed(false);
    try {
      const next = await api<Result>(
        "/assistant",
        { text: turns.join("\n"), kind: format },
        ctrl.signal,
      );
      if (ctrl.signal.aborted) return;
      change(next);
      setHistory(turns);
      if (turns !== history) setQuery("");
    } catch {
      if (ctrl.signal.aborted) return;
      change(undefined);
      setFailed(true);
    }
  }
  return (
    <section className="experiment">
      <div className="tools" role="group" aria-label="Search format">
        {[
          ["", "All titles"],
          ["movie", "Movies"],
          ["tv", "TV series"],
        ].map(([value, label]) => (
          <button
            key={value}
            aria-pressed={kind === value}
            disabled={busy}
            onClick={() => {
              if (kind === value) return;
              chooseKind(value);
              if (history.length) ask(history, value);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <h3>Ask DiscoverIQ</h3>
      <p>
        Describe a story, setting or theme. Refine it with “after 2010” or
        “above 7” (TMDB scores out of 10).
      </p>
      {history.map((h, i) => (
        <p key={i}>You · {h}</p>
      ))}
      <form
        className="tools"
        onSubmit={(e) => {
          e.preventDefault();
          if (!query.trim() || busy) return;
          ask([...history, query.trim()].slice(-4), kind);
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
            chooseKind("");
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
      {!!result?.related?.length && (
        <p>Related themes · {result.related.join(" · ")}</p>
      )}
      {!busy && (
        <div className="tools">
          {result?.items.slice(0, 3).map((m) => (
            <button key={m.id} onClick={() => open(m)}>
              {title(m)} {m.score != null ? " · " + m.score.toFixed(1) : ""}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
