import { useState, useEffect } from "react";
import { api, title, type Movie } from "./api";

export function Online({
  term,
  local,
  open,
}: {
  term: string;
  local: Movie[];
  open: (m: Movie) => void;
}) {
  const [online, toggle] = useState(localStorage.getItem("online") !== "off");
  const [manual, start] = useState(false);
  const [matches, set] = useState<Movie[]>();
  const [failed, fail] = useState(false);
  const needed =
    manual ||
    (online &&
      term.length >= 2 &&
      !local.some((m) => title(m).toLowerCase() === term.toLowerCase()));
  useEffect(() => {
    if (!needed) return;
    const controller = new AbortController();
    const timer = setTimeout(
      () => {
        api<Movie[]>("/lookup", { text: term }, controller.signal)
          .then(set)
          .catch(() => {
            if (!controller.signal.aborted) fail(true);
          });
      },
      manual ? 0 : 800,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [term, manual, needed]);
  const extra = matches?.filter((m) => !local.some((x) => x.id === m.id));
  return (
    <div className="tools">
      <label>
        <input
          type="checkbox"
          checked={online}
          onChange={(e) => {
            toggle(e.target.checked);
            localStorage.setItem("online", e.target.checked ? "on" : "off");
          }}
        />{" "}
        Send missing titles to TMDB
      </label>
      {!needed && <button onClick={() => start(true)}>Search TMDB</button>}
      {needed && (
        <span role="status">
          {failed
            ? "TMDB unavailable. Local results are still available."
            : !matches
              ? "Checking TMDB…"
              : extra?.length
                ? "Added to your catalog"
                : "No additional titles"}
        </span>
      )}
      {needed &&
        extra?.map((m) => (
          <button key={m.id} onClick={() => open(m)}>
            {title(m)} · {m.kind === "tv" ? "Series" : "Film"}
          </button>
        ))}
    </div>
  );
}
