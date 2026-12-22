import { useState } from "react";
import { api, profile, user, useQuery, type Movie, type Entry } from "./api";
import type { MediaResult } from "./Media";

type Profile = { id: number; name: string };
type Person = { role: string; name: string };
type Item = Movie & { label: string; added: string };
type Shelf = { items: Item[]; people: Person[] };

export function useShelf(revision: number, changed: () => void) {
  const { data, error } = useQuery<Shelf>(user + "/library", revision);
  const [failed, fail] = useState(false);
  const [busy, wait] = useState(false);
  const items = data?.items ?? [];
  async function save(path: string, body: object) {
    wait(true);
    fail(false);
    try {
      await api(user + path, body);
      changed();
    } catch {
      fail(true);
    } finally {
      wait(false);
    }
  }
  return {
    items,
    people: data?.people ?? [],
    save,
    busy: busy || !data,
    error: error || failed,
    labels: [...new Set(["Watched", ...items.map((i) => i.label)])],
  };
}
type Model = ReturnType<typeof useShelf>;

export function Dashboard({
  shelf,
  entries,
  select,
  current,
}: {
  shelf: Model;
  entries: Entry[];
  select: (s: string) => void;
  current: string;
}) {
  const profiles = useQuery<Profile[]>("/profiles");
  const [name, setName] = useState("");
  const [failed, fail] = useState(false);
  const ratings = entries.flatMap((e) => (e.score ? [e.score] : []));
  const switchTo = (id: number) => location.assign("/?profile=" + id);
  return (
    <section className="dashboard">
      <form
        className="tools"
        onSubmit={async (e) => {
          e.preventDefault();
          if (!name.trim()) return;
          try {
            switchTo((await api<Profile>("/profiles", { name })).id);
          } catch {
            fail(true);
          }
        }}
      >
        <select
          aria-label="Profile"
          value={profile}
          onChange={(e) => switchTo(Number(e.target.value))}
        >
          {profiles.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <input
          aria-label="Profile name"
          maxLength={32}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="New profile"
        />
        <button disabled={!name.trim()}>Create or open</button>
      </form>
      {(failed || profiles.error || shelf.error) && (
        <p role="alert">Library update unavailable.</p>
      )}
      <p>
        {shelf.items.filter((i) => i.label === "Watched").length} watched ·{" "}
        {entries.filter((e) => e.liked).length} liked · {ratings.length} rated{" "}
        {ratings.length > 0 &&
          " · " +
            (ratings.reduce((a, b) => a + b, 0) / ratings.length).toFixed(1) +
            " average"}
      </p>
      <div className="tools">
        {shelf.labels.map((l) => (
          <button
            key={l}
            aria-pressed={l === current}
            onClick={() => select(l === current ? "" : l)}
          >
            {l}
          </button>
        ))}
      </div>
      {shelf.people.length > 0 && (
        <>
          <h3>Favorite people</h3>
          <div className="tools">
            {shelf.people.map((p) => (
              <button
                key={p.role + p.name}
                disabled={shelf.busy}
                onClick={() => shelf.save("/people", { ...p, selected: false })}
              >
                {p.role} · {p.name} ×
              </button>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

export function Organize({
  movie,
  media,
  shelf,
}: {
  movie: Movie;
  media?: MediaResult;
  shelf: Model;
}) {
  const [label, setLabel] = useState("");
  const tmdb = media?.tmdb;
  const people = [
    ...(tmdb?.directors ?? []).map((name) => ({ name, role: "Director" })),
    ...(tmdb?.cast ?? []).map(({ name }) => ({ name, role: "Actor" })),
  ];
  const collect = (label: string, selected: boolean) =>
    shelf.save("/library/" + movie.id, { label, selected });
  return (
    <>
      <h3>My collections</h3>
      <form
        className="tools"
        onSubmit={(e) => {
          e.preventDefault();
          if (label.trim()) {
            collect(label, true);
            setLabel("");
          }
        }}
      >
        {shelf.labels.map((l) => {
          const has = shelf.items.some(
            (i) => i.id === movie.id && i.label === l,
          );
          return (
            <button
              type="button"
              key={l}
              disabled={shelf.busy}
              aria-pressed={has}
              onClick={() => collect(l, !has)}
            >
              {l}
            </button>
          );
        })}
        <input
          aria-label="New collection"
          maxLength={60}
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="New collection"
        />
        <button disabled={shelf.busy || !label.trim()}>Add</button>
      </form>
      {shelf.error && <p role="alert">Library unavailable. Try again.</p>}
      {!!people.length && (
        <>
          <h3>Favorite a director or actor</h3>
          <div className="tools">
            {people.map((p, i) => {
              const selected = shelf.people.some(
                (f) => f.role === p.role && f.name === p.name,
              );
              return (
                <button
                  key={i}
                  disabled={shelf.busy}
                  aria-pressed={selected}
                  onClick={() =>
                    shelf.save("/people", { ...p, selected: !selected })
                  }
                >
                  {p.role === "Director" ? "Director · " : ""}
                  {p.name}
                </button>
              );
            })}
          </div>
        </>
      )}
    </>
  );
}
