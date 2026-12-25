import { useState, useRef, useEffect } from "react";
import { ExternalLink, CirclePlay } from "lucide-react";
import { useQuery, type Movie } from "./api";
import { Art } from "./Art";

type Metadata = {
  tmdbId: number;
  poster: string | null;
  backdrop: string | null;
  overview: string;
  rating: number;
  votes: number;
  runtime: number;
  cast: { name: string; character: string }[];
  trailer: string | null;
  status?: string;
  episodes?: number;
  seasons?: number;
  directors?: string[];
  streaming?: { country: string; services: string[] }[];
};
export type MediaResult = {
  kind?: string;
  tmdb: Metadata | null;
  average: number | null;
  votes: number;
  unavailable: boolean;
};

export function Artwork({
  movie,
  wide = false,
  enabled,
  detail,
}: {
  movie: Movie;
  wide?: boolean;
  enabled: boolean;
  detail?: MediaResult;
}) {
  const anchor = useRef<HTMLSpanElement>(null);
  const [visible, show] = useState(wide);
  const [failed, setFailed] = useState("");
  useEffect(() => {
    if (!enabled || visible || !anchor.current) return;
    const observer = new IntersectionObserver(
      (rows) => {
        if (rows.some((row) => row.isIntersecting)) {
          show(true);
          observer.disconnect();
        }
      },
      { rootMargin: "140px" },
    );
    observer.observe(anchor.current);
    return () => observer.disconnect();
  }, [enabled, visible]);
  const preview = useQuery<MediaResult>(
    enabled && visible && !detail ? "/movies/" + movie.id + "/media" : "",
  );
  const data = (detail ?? preview.data)?.tmdb;
  const image = wide ? (data?.backdrop ?? data?.poster) : data?.poster;
  return (
    <>
      {enabled && !visible && (
        <span aria-hidden="true" className="mediaAnchor" ref={anchor} />
      )}
      {image && image !== failed ? (
        <img
          className="art"
          referrerPolicy="no-referrer"
          alt=""
          src={image}
          onError={() => setFailed(image)}
        />
      ) : (
        <Art movie={movie} wide={wide} />
      )}
      {!wide && !detail && data && data.votes > 0 && (
        <span className="score" title="TMDB rating out of 10">
          ★ {data.rating.toFixed(1)}
        </span>
      )}
    </>
  );
}

export function Scores({ data }: { data?: MediaResult }) {
  if (!data) return null;
  const movie = data.tmdb;
  return (
    <div className="scores">
      {movie && movie.votes > 0 && (
        <span>
          TMDB <b>{movie.rating.toFixed(1)}/10</b> ·{" "}
          {movie.votes.toLocaleString()} votes
        </span>
      )}
      {data.average !== null && (
        <span>
          MovieLens <b>{data.average.toFixed(1)}/5</b> ·{" "}
          {data.votes.toLocaleString()} votes
        </span>
      )}
      {movie && movie.runtime > 0 && <span>{movie.runtime} min</span>}
    </div>
  );
}

export function MovieExtras({
  data,
  enabled,
}: {
  data?: MediaResult;
  enabled: boolean;
}) {
  const [country, region] = useState(localStorage.getItem("region") || "US");
  const movie = data?.tmdb;
  const base =
    "https://www.themoviedb.org/" +
    (movie && movie.tmdbId && data?.kind === "tv" ? "tv/" : "movie/");
  if (!enabled) return null;
  if (!data) return <p>Looking up movie details…</p>;
  if (!movie)
    return (
      <p className="sub">
        {data.unavailable
          ? "TMDB is unavailable right now."
          : "No unique TMDB match for this title and release year."}
      </p>
    );
  return (
    <section className="extras">
      {movie.overview && <p>{movie.overview}</p>}
      <div className="actions">
        {movie.trailer && (
          <a
            className="primary"
            target="_blank"
            rel="noreferrer"
            href={movie.trailer}
          >
            <CirclePlay size={18} />
            Watch trailer
          </a>
        )}
        <a
          className="action"
          href={base + movie.tmdbId}
          target="_blank"
          rel="noreferrer"
        >
          View on TMDB <ExternalLink size={15} />
        </a>
      </div>
      {movie.streaming && (
        <div className="tools">
          <select
            aria-label="Streaming region"
            value={country}
            onChange={(e) => {
              region(e.target.value);
              localStorage.setItem("region", e.target.value);
            }}
          >
            {[
              ...new Set([
                country,
                "US",
                "CA",
                ...movie.streaming.map((r) => r.country),
              ]),
            ]
              .sort()
              .map((r) => (
                <option key={r}>{r}</option>
              ))}
          </select>
          <span>
            {movie.streaming
              .find((r) => r.country === country)
              ?.services.join(" · ") || "No subscription listings"}
          </span>
          <a
            href={base + movie.tmdbId + "/watch?locale=" + country}
            target="_blank"
            rel="noreferrer"
          >
            Availability by JustWatch via TMDB ↗
          </a>
        </div>
      )}
      {movie.cast.length > 0 && (
        <>
          <h3>Cast</h3>
          <ul>
            {movie.cast.map((actor, i) => (
              <li key={i}>
                <strong>{actor.name}</strong>
                <small>{actor.character}</small>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

export function Credits() {
  return (
    <footer className="credits">
      <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
        <img
          width="60"
          alt="TMDB"
          referrerPolicy="no-referrer"
          src="https://upload.wikimedia.org/wikipedia/commons/8/89/Tmdb.new.logo.svg"
        />
      </a>
      <div>
        <strong>Movie data and images from TMDB</strong>
        <br />
        This product uses the TMDB API but is not endorsed or certified by TMDB.
        <br />
        <a
          href="https://commons.wikimedia.org/wiki/File:Tmdb.new.logo.svg"
          rel="noreferrer"
          target="_blank"
        >
          Logo by Travis Bell
        </a>{" "}
        ·{" "}
        <a
          href="https://creativecommons.org/licenses/by-sa/4.0/"
          rel="noreferrer"
          target="_blank"
        >
          CC BY-SA 4.0
        </a>
      </div>
    </footer>
  );
}
