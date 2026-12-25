import { useState, useEffect } from "react";
import { api } from "./api";

export const defaults = {
  since: "",
  sort: "id",
  shelf: "",
  country: "",
  language: "",
  kind: "",
  score: "0",
  service: "",
  status: "",
  minutes: "0",
  episodes: "0",
};
type Options = typeof defaults;
const destinations = [
  ["K-drama", "tv", "ko", "Drama"],
  ["C-drama", "tv", "zh", "Drama"],
  ["Bollywood", "movie", "hi", ""],
  ["Anime", "tv", "ja", "Animation"],
  ["Bengali", "", "bn", ""],
  ["Tamil", "", "ta", ""],
  ["Telugu", "", "te", ""],
  ["Thai series", "tv", "th", ""],
  ["Turkish series", "tv", "tr", ""],
  ["Japanese drama", "tv", "ja", "Drama"],
  ["French cinema", "movie", "fr", ""],
  ["Spanish cinema", "movie", "es", ""],
];
const choices = [
  ["score", "TMDB rating", "0", ["6", "7", "8", "9"]],
  [
    "status",
    "Series status",
    "",
    ["Returning Series", "Ended", "In Production", "Canceled"],
  ],
  ["minutes", "Runtime", "0", ["30", "60", "90", "120", "150", "180"]],
  ["episodes", "Episodes", "0", ["8", "12", "16", "24", "50", "100"]],
  [
    "service",
    "Streaming · US",
    "",
    [
      "Netflix",
      "Amazon Prime Video",
      "Disney+",
      "Apple TV+",
      "Hulu",
      "Crunchyroll",
    ],
  ],
] as const;
export function World({
  options,
  change,
  reset,
  genre,
  more,
}: {
  more?: () => void;
  options: Options;
  change: (v: Options) => void;
  reset: (v: Options, g: string) => void;
  genre: string;
}) {
  const [pending, setPending] = useState(false);
  const [message, say] = useState("");
  const [page, next] = useState(1);
  useEffect(() => {
    next(1);
    say("");
  }, [options, genre]);
  return (
    <div className="world">
      <div className="tools">
        <strong>Browse by format</strong>
        {[
          ["", "All titles"],
          ["movie", "Movies"],
          ["tv", "TV series"],
        ].map(([kind, label]) => (
          <button
            key={kind}
            aria-pressed={options.kind === kind}
            onClick={() =>
              change({ ...options, kind, shelf: "", episodes: "0", status: "" })
            }
          >
            {label}
          </button>
        ))}
        <button onClick={() => reset(defaults, "")}>Clear filters</button>
      </div>
      <div className="destinations">
        {destinations.map(([label, kind, language, g]) => (
          <button
            key={label}
            aria-pressed={
              options.language === language &&
              options.kind === kind &&
              genre === g
            }
            onClick={() =>
              reset({ ...defaults, language, kind, sort: "popular" }, g)
            }
          >
            {label}
          </button>
        ))}
      </div>
      <details>
        <summary>Rating, duration & streaming</summary>
        <div className="tools">
          {choices.map(([k, label, empty, values]) => (
            <select
              key={k}
              aria-label={label}
              value={options[k]}
              onChange={(e) => change({ ...options, [k]: e.target.value })}
            >
              <option value={empty}>{label}</option>
              {values.map((v) => (
                <option key={v} value={v}>
                  {k === "score"
                    ? v + "+ / 10"
                    : k === "minutes"
                      ? "Up to " + v + " min"
                      : k === "episodes"
                        ? "Up to " + v + " episodes"
                        : v}
                </option>
              ))}
            </select>
          ))}
        </div>
        {more && !options.shelf && (
          <div className="tools">
            <button
              disabled={pending || page > 100}
              onClick={async () => {
                setPending(true);
                say("");
                try {
                  const count = await api<number>("/expand", {
                    ...options,
                    genre,
                    page,
                  });
                  next(page + 1);
                  more();
                  say(
                    "Checked " +
                      count +
                      " titles. Only matching titles are shown.",
                  );
                } catch {
                  say("Could not update metadata. Try again.");
                } finally {
                  setPending(false);
                }
              }}
            >
              {pending
                ? "Checking TMDB…"
                : "Find more with these filters on TMDB"}
            </button>
            <span role="status">{message}</span>
          </div>
        )}
        <small>
          Filters use known metadata. Runtime, series status and US subscription
          listings fill in as details refresh. Availability by JustWatch via
          TMDB.
        </small>
      </details>
    </div>
  );
}
