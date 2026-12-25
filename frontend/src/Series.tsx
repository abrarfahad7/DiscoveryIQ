import { useState } from "react";
import { api, user, title, useQuery, type Movie } from "./api";
import type { MediaResult } from "./Media";

type Episode = {
  number: number;
  title: string;
  aired?: string;
  summary?: string;
  runtime?: number;
  watched: boolean;
};
type Progress = Movie & {
  season: number;
  number: number;
  completed: number;
  total?: number;
};

export function Continue({
  open,
  revision,
}: {
  open: (m: Movie) => void;
  revision: number;
}) {
  const list = useQuery<Progress[]>(user + "/series", revision);
  if (!list.data?.length) return null;
  return (
    <section>
      <h3>Continue watching</h3>
      <div className="tools">
        {list.data.map((p) => (
          <button
            key={p.id}
            onClick={() => open({ ...p, genres: [], kind: "tv" })}
          >
            {title(p)} · Last watched S{p.season} E{p.number} · {p.completed}
            {p.total ? "/" + p.total : ""} watched
          </button>
        ))}
      </div>
    </section>
  );
}

export function Episodes({
  movie,
  media,
  changed,
}: {
  movie: Movie & { season?: number };
  media?: MediaResult;
  changed: () => void;
}) {
  const [season, setSeason] = useState(movie.season ?? 1);
  const [revision, refresh] = useState(0);
  const [busy, wait] = useState(false);
  const [failed, fail] = useState(false);
  const path = user + "/series/" + movie.id + "/" + season;
  const list = useQuery<Episode[]>(path, revision);
  const info = media?.tmdb;
  return (
    <section>
      <h3>Episodes</h3>
      <div className="tools">
        <button disabled={season <= 1} onClick={() => setSeason(season - 1)}>
          Previous season
        </button>
        <strong>Season {season}</strong>
        <button
          disabled={season >= (info?.seasons || 1000)}
          onClick={() => setSeason(season + 1)}
        >
          Next season
        </button>
        {info?.status}{" "}
        {info?.episodes ? " · " + info.episodes + " episodes" : ""}
      </div>
      {failed && <p role="alert">Could not save progress.</p>}
      {list.error ? (
        <p>Episodes unavailable. Try again later.</p>
      ) : !list.data ? (
        <p>Loading episodes…</p>
      ) : !list.data.length ? (
        <p>No episodes listed for this season.</p>
      ) : (
        <div style={{ maxHeight: "360px", overflowY: "auto" }}>
          {list.data.map((e) => (
            <div
              key={e.number}
              style={{ borderTop: "1px solid var(--line)", padding: "14px 0" }}
            >
              <label>
                <input
                  type="checkbox"
                  checked={e.watched}
                  disabled={busy}
                  onChange={async () => {
                    wait(true);
                    fail(false);
                    try {
                      await api(path + "/" + e.number, { watched: !e.watched });
                      refresh((n) => n + 1);
                      changed();
                    } catch {
                      fail(true);
                    } finally {
                      wait(false);
                    }
                  }}
                />{" "}
                <strong>
                  {e.number}. {e.title}
                </strong>
              </label>
              <small>
                {" "}
                · {e.aired || "Date pending"}{" "}
                {e.runtime ? " · " + e.runtime + " min" : ""}
              </small>
              {e.summary && <p>{e.summary}</p>}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
