import { useEffect, useMemo } from "react";
import { user, type Movie } from "./api";

export function useImpressions(feed: Movie[] | undefined, slide: number) {
  const session = useMemo(() => {
    const requestId = crypto.randomUUID();
    const seen = new Set<number>();
    return (movieId: number, clicked: boolean) => {
      if (!clicked && seen.has(movieId)) return;
      seen.add(movieId);
      fetch("/api" + user + "/impressions", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ requestId, movieId, clicked }),
        keepalive: true,
      })
        .then((response) => {
          if (!response.ok) seen.delete(movieId);
        })
        .catch(() => seen.delete(movieId));
    };
  }, [feed]);

  useEffect(() => {
    if (!feed) return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.intersectionRatio >= 0.5) {
            session(Number(entry.target.getAttribute("data-pick")), false);
            observer.unobserve(entry.target);
          }
        }
      },
      { threshold: 0.5 },
    );
    document
      .querySelectorAll("main [data-pick]")
      .forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [session, slide, feed]);

  return (movie: Movie) => session(movie.id, true);
}
