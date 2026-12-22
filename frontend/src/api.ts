import { useEffect, useState } from "react";

export type Movie = {
  id: number;
  title: string;
  genres: string[];
  kind?: "movie" | "tv";
  personalized?: boolean;
};
export type State = {
  liked: boolean;
  saved: boolean;
  dismissed: boolean;
  score?: number;
};
export type Entry = Movie & State;
export type Page = { items: Movie[]; total: number };
const requested = Number(new URLSearchParams(location.search).get("profile"));
export const profile =
  Number.isSafeInteger(requested) && requested >= 10001 ? requested : 10001;
export const user = "/users/" + profile;
export const empty = { liked: false, saved: false, dismissed: false };

export function title(movie: Movie) {
  return movie.title
    .replace(/\s*\(\d{4}\)\s*$/, "")
    .replace(/^(.+), (A|An|The)$/, "$2 $1");
}
export const year = (movie: Movie) => movie.title.match(/\((\d{4})\)\s*$/)?.[1];

export async function api<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const res = await fetch("/api" + path, {
    signal,
    ...(body
      ? {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!res.ok) throw Error("Request failed");
  return res.json();
}

export async function library(signal: AbortSignal) {
  const entries: Entry[] = [];
  for (let page = 0; ; page++) {
    const batch = await api<
      (State & Omit<Movie, "id"> & { movieId: number })[]
    >(user + "/preferences?page=" + page, undefined, signal);
    entries.push(...batch.map((row) => ({ ...row, id: row.movieId })));
    if (batch.length < 100) return entries;
  }
}

export function useQuery<T>(
  path: string,
  revision = 0,
): { data?: T; error?: boolean } {
  const [state, set] = useState<{ path: string; data?: T; error?: boolean }>({
    path: "",
  });
  useEffect(() => {
    if (!path) return;
    const ctrl = new AbortController();
    api<T>(path, undefined, ctrl.signal)
      .then((data) => set({ path, data }))
      .catch(() => {
        if (!ctrl.signal.aborted) set({ path, error: true });
      });
    return () => ctrl.abort();
  }, [path, revision]);
  return path === state.path ? state : {};
}
