import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Compass,
  Heart,
  Sun,
  Moon,
  Search,
  Sparkles,
  Star,
  X,
  EyeOff,
  Undo2,
  Clapperboard,
} from "lucide-react";
import { useImpressions } from "./useImpressions";
import { api, title, useQuery, user, year, profile } from "./api";
import type { Movie, Page } from "./api";
import { useLibrary } from "./useLibrary";
import { Dashboard, Organize, useShelf } from "./Library";
import { Continue, Episodes } from "./Series";
import { Refresh } from "./Refresh";
import { World, defaults } from "./World";
import { Online } from "./Online";
import { Assistant, type Answer } from "./Assistant";
import { Experiment } from "./Experiment";
import {
  Artwork,
  Credits,
  Scores,
  MovieExtras,
  type MediaResult,
} from "./Media";
import "@fontsource-variable/dm-sans";
import "@fontsource/dm-serif-display/400.css";
import "./styles.css";

type View = "Discover" | "Explore" | "My library";
const filters = ["Saved", "Liked", "Rated", "Hidden"] as const;
type Filter = (typeof filters)[number];

function App() {
  const [view, setView] = useState<View>("Discover");
  const [filter, setFilter] = useState<Filter>("Saved");
  const [query, setQuery] = useState("");
  const [term, setTerm] = useState("");
  const [answer, setAnswer] = useState<Answer>();
  const [semantic, setSemantic] = useState(false);
  const [dark, setDark] = useState(localStorage.getItem("theme") === "night");
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "night" : "day";
    localStorage.setItem("theme", document.documentElement.dataset.theme);
  }, [dark]);
  const [options, setOptions] = useState(defaults);
  const [genre, setGenre] = useState("");
  const [page, setPage] = useState(0);
  const [revision, refresh] = useState(0);
  const shelf = useShelf(revision, () => refresh((v) => v + 1));
  const [collection, choose] = useState("");
  const [slide, setSlide] = useState(0);
  const [active, open] = useState<Movie>();
  const enabled = useQuery<boolean>("/tmdb/enabled").data === true;
  const details = useQuery<MediaResult>(
    active ? "/movies/" + active.id + "/media?full=true" : "",
  );
  const dialog = useRef<HTMLDialogElement>(null);
  const { entries, busy, error, notice, state, change } = useLibrary(
    () => {
      refresh((n) => n + 1);
      setSlide(0);
    },
    () => open(undefined),
  );
  const feed = useQuery<Movie[]>(
    view === "Discover" ? user + "/recommendations?limit=25" : "",
    revision,
  );
  const regions = useQuery<{ country: string[]; language: string[] }>(
    "/regions",
  ).data;
  const [tuning, tune] = useState(false);
  const [savingTaste, setSavingTaste] = useState(false);
  const [tasteError, tasteFailed] = useState(false);
  const tastes = useQuery<string[]>(user + "/taste", revision);
  const seed = entries.find(
    (e) => !e.dismissed && (e.liked || (e.score ?? 0) >= 4),
  );
  const related = useQuery<Movie[]>(
    view === "Discover" && seed ? "/movies/" + seed.id + "/similar" : "",
  );
  const suggestions = related.data?.filter(
    (m) =>
      !state(m).dismissed &&
      !state(m).liked &&
      !state(m).score &&
      !feed.data?.some((p) => p.id === m.id),
  );
  const genres = useQuery<string[]>("/genres", revision);
  const catalog = useQuery<Page>(
    view === "Explore" && !answer
      ? (semantic && term ? "/semantic?" : "/movies?") +
          new URLSearchParams({
            title: term,
            genre,
            ...(semantic ? { kind: options.kind } : options),
            page: String(page),
            size: "24",
          })
      : "",
    revision,
  );
  const visibleAnswer =
    genre && answer && answer !== "pending"
      ? {
          ...answer,
          items: answer.items.filter((m) => m.genres.includes(genre)),
        }
      : answer;
  const matches =
    visibleAnswer === "pending" ? undefined : visibleAnswer?.items;
  const search: { data?: Page; error?: boolean } = matches
    ? { data: { items: matches, total: matches.length } }
    : catalog;
  const similar = useQuery<Movie[]>(
    active ? "/movies/" + active.id + "/similar" : "",
  );
  useEffect(() => {
    const timer = setTimeout(() => setTerm(query.trim()), 250);
    return () => clearTimeout(timer);
  }, [query]);
  useEffect(() => {
    if (active) {
      dialog.current?.showModal();
      dialog.current?.scrollTo(0, 0);
    } else dialog.current?.close();
  }, [active]);

  function navigate(next: View) {
    setAnswer(undefined);
    setView(next);
    setQuery("");
    setTerm("");
    setSemantic(false);
    setGenre("");
    setOptions(defaults);
    setPage(0);
    setSlide(0);
    window.scrollTo(0, 0);
  }

  function save(m: Movie, large = false) {
    const saved = state(m).saved;
    return (
      <button
        className={large ? "action" : "pin"}
        aria-label={(saved ? "Remove from saved: " : "Save: ") + title(m)}
        aria-pressed={saved}
        disabled={busy}
        onClick={() =>
          change(
            m,
            { saved: !saved },
            saved ? "Removed from saved" : "Saved to your library",
          )
        }
      >
        <Bookmark size={18} fill={saved ? "currentColor" : "none"} />
        {large && (saved ? "Saved" : "Save")}
      </button>
    );
  }

  const track = useImpressions(
    view === "Discover" ? feed.data : undefined,
    slide,
  );
  function card(m: Movie, discovery = false) {
    return (
      <article key={m.id} data-pick={discovery ? m.id : undefined}>
        <button
          className="cover"
          onClick={() => {
            if (discovery) track(m);
            open(m);
          }}
          aria-label={"Details: " + title(m)}
        >
          <div className="poster">
            <Artwork movie={m} enabled={enabled} />
          </div>
          <strong>{title(m)}</strong>
          <small>
            {[year(m), m.id >= 1500000000 ? "TV series" : m.genres[0]]
              .filter(Boolean)
              .join("  ·  ")}
          </small>
        </button>
        {save(m)}
      </article>
    );
  }

  const picks = feed.data ?? [];
  const count = Math.min(5, picks.length);
  const index = slide % Math.max(count, 1);
  const hero = picks[index];
  const personal = hero?.personalized;
  const filtered = entries.filter(
    (e) =>
      ({ Saved: e.saved, Liked: e.liked, Rated: e.score, Hidden: e.dismissed })[
        filter
      ],
  );
  const selected = shelf.labels.includes(collection) ? collection : "";
  const movies =
    view === "Discover"
      ? picks.filter((m) => m.id !== hero?.id)
      : view === "Explore"
        ? search.data?.items
        : selected
          ? shelf.items.filter((i) => i.label === selected)
          : filtered;
  const current = active && state(active);
  const feedback = (
    <>
      {error && (
        <div role="alert">
          {error} <button onClick={() => location.reload()}>Reload</button>
        </div>
      )}
      {notice && <div role="status">{notice}</div>}
    </>
  );
  const loading =
    (view === "Discover" && !feed.data) ||
    (view === "Explore" && !search.data) ||
    (view === "My library" && busy && !entries.length);
  const failed = feed.error || search.error || genres.error;

  return (
    <>
      <header>
        <div className="wrap bar">
          <button className="brand" onClick={() => navigate("Discover")}>
            <Clapperboard />
            Discover<span>IQ</span>
          </button>
          <nav>
            {(["Discover", "Explore", "My library"] as const).map((name) => (
              <button
                key={name}
                aria-current={view === name ? "page" : undefined}
                onClick={() => navigate(name)}
              >
                {name}
              </button>
            ))}
          </nav>
          <label className="search">
            <Search size={18} />
            <input
              type="search"
              value={query}
              maxLength={200}
              placeholder="Movies & series"
              aria-label="Search movies"
              onChange={(e) => {
                setView("Explore");
                setAnswer(undefined);
                setQuery(e.target.value);
                setPage(0);
                window.scrollTo(0, 0);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  setView("Explore");
                  setPage(0);
                }
              }}
            />
          </label>
          <button
            aria-label={dark ? "Light mode" : "Dark mode"}
            onClick={() => setDark(!dark)}
          >
            {dark ? <Sun /> : <Moon />}
          </button>
          <span className="avatar" title={"Profile " + profile}>
            {profile < 11000 ? "D" + (profile - 10000) : "Me"}
          </span>
        </div>
      </header>
      <main className="wrap">
        {view === "Discover" && hero && (
          <section className="hero" data-pick={hero.id}>
            <Artwork movie={hero} enabled={enabled} wide />
            <div className="feature">
              <div className="eyebrow">
                <Sparkles size={16} />
                {personal ? "Picked for you" : "Popular now"}
              </div>
              <h1 className={title(hero).length > 28 ? "long" : ""}>
                {title(hero)}
              </h1>
              <p>
                {[year(hero), ...hero.genres.slice(0, 3)]
                  .filter(Boolean)
                  .join("  ·  ")}
              </p>
              <div className="actions">
                <button
                  className="primary"
                  onClick={() => {
                    track(hero);
                    open(hero);
                  }}
                >
                  View details <ArrowRight size={18} />
                </button>
                {save(hero, true)}
              </div>
            </div>
            {count > 1 && (
              <div className="slider">
                <button
                  aria-label="Previous pick"
                  onClick={() => setSlide((index + count - 1) % count)}
                >
                  <ChevronLeft />
                </button>
                <span>
                  {index + 1} / {count}
                </span>
                <button
                  aria-label="Next pick"
                  onClick={() => setSlide((index + 1) % count)}
                >
                  <ChevronRight />
                </button>
              </div>
            )}
          </section>
        )}
        <div className="sectionTitle">
          <h2>
            {view === "Discover"
              ? picks.some((m) => m.personalized)
                ? "For you"
                : "Popular picks"
              : view === "Explore"
                ? term
                  ? "Search results"
                  : "Explore the world"
                : "My library"}
          </h2>
          {view === "Discover" && (
            <button onClick={() => navigate("Explore")}>
              Explore all <ArrowRight size={17} />
            </button>
          )}
          {view === "Explore" && (
            <select
              aria-label="Genre"
              value={genre}
              onChange={(e) => {
                setGenre(e.target.value);
                setPage(0);
              }}
            >
              <option value="">All genres</option>
              {genres.data?.map((g) => (
                <option key={g}>{g}</option>
              ))}
            </select>
          )}
        </div>
        {view === "Explore" && (
          <div className="tabs">
            <button
              aria-pressed={!semantic}
              onClick={() => {
                setAnswer(undefined);
                setSemantic(false);
                setPage(0);
              }}
            >
              Title
            </button>
            <button
              aria-pressed={semantic}
              onClick={() => {
                setSemantic(true);
                setPage(0);
              }}
            >
              Natural language
            </button>
          </div>
        )}
        {view === "Explore" && !semantic && (
          <World
            more={enabled && !term ? () => refresh((n) => n + 1) : undefined}
            options={options}
            genre={genre}
            change={(v) => {
              setOptions(v);
              setPage(0);
            }}
            reset={(v, g) => {
              navigate("Explore");
              setOptions(v);
              setGenre(g);
            }}
          />
        )}
        {view === "Explore" && !semantic && (
          <div className="tools">
            <select
              aria-label="Chart"
              value={options.shelf}
              onChange={(e) => {
                setOptions({ ...options, shelf: e.target.value });
                setPage(0);
              }}
            >
              <option value="">All charts</option>
              <option value="series">Trending series</option>
              <option value="airing">On the air</option>
              <option value="soon">Upcoming series</option>
              <option value="korea">Popular Korean TV</option>
              <option value="netflix">New on Netflix · US</option>
              <option value="trending">Trending this week</option>
              <option value="popular">Popular on TMDB</option>
              <option value="now">In theaters · US</option>
              <option value="upcoming">Upcoming · US</option>
            </select>
            {(["country", "language"] as const).map((k) => (
              <select
                key={k}
                aria-label={k}
                value={options[k]}
                onChange={(e) => {
                  setOptions({ ...options, [k]: e.target.value });
                  setPage(0);
                }}
              >
                <option value="">
                  {k === "country" ? "All countries" : "All languages"}
                </option>
                {regions?.[k].map((code) => (
                  <option key={code} value={code}>
                    {new Intl.DisplayNames(["en"], {
                      type: k === "country" ? "region" : "language",
                    }).of(code)}
                  </option>
                ))}
              </select>
            ))}
            <select
              aria-label="Released since"
              value={options.since}
              onChange={(e) => {
                setOptions({ ...options, since: e.target.value });
                setPage(0);
              }}
            >
              <option value="">All years</option>
              {[
                new Date().getFullYear(),
                2025,
                2020,
                2010,
                2000,
                1990,
                1980,
                1970,
                1960,
                1950,
              ].map((y) => (
                <option key={y} value={y}>
                  Since {y}
                </option>
              ))}
            </select>
            <select
              disabled={!!options.shelf}
              aria-label="Order"
              value={options.sort}
              onChange={(e) => {
                setOptions({ ...options, sort: e.target.value });
                setPage(0);
              }}
            >
              <option value="id">Catalog order</option>
              <option value="popular">Most popular</option>
              <option value="score">Top rated</option>
              <option value="recent">Newest first</option>
              <option value="alpha">Title A–Z</option>
            </select>
            <small>{search.data?.total?.toLocaleString()} titles</small>
            {enabled && <Refresh done={() => refresh((n) => n + 1)} />}
          </div>
        )}
        {view === "Explore" &&
          !semantic &&
          enabled &&
          !genre &&
          !options.language &&
          !options.shelf &&
          !options.country &&
          term &&
          page === 0 &&
          search.data && (
            <Online
              key={term}
              term={term}
              local={search.data.items}
              open={open}
            />
          )}
        {view === "Explore" && semantic && (
          <Assistant
            key={query}
            open={open}
            answer={visibleAnswer}
            kind={options.kind}
            chooseKind={(kind) => {
              setPage(0);
              setOptions({ ...options, kind });
            }}
            change={(next) => {
              setPage(0);
              setAnswer(next);
            }}
          />
        )}
        {matches && (
          <p className="sub">
            {matches.length} assistant{" "}
            {matches.length === 1 ? "match" : "matches"}
            {genre ? " in " + genre : ""}
          </p>
        )}
        {view === "My library" && <Continue open={open} revision={revision} />}
        {view === "My library" && <Experiment />}
        {view === "My library" && (
          <Dashboard
            shelf={shelf}
            entries={entries}
            current={selected}
            select={choose}
          />
        )}
        {view === "My library" && (
          <div className="tabs">
            {filters.map((f) => (
              <button
                key={f}
                aria-pressed={!selected && filter === f}
                onClick={() => {
                  choose("");
                  setFilter(f);
                }}
              >
                {f}
              </button>
            ))}
          </div>
        )}
        {view === "Discover" && hero && (
          <p className="sub">
            {picks.some((m) => m.personalized)
              ? "Based on your feedback and favorite genres." +
                (picks.some((m) => !m.personalized)
                  ? " Popular picks fill out the list."
                  : "")
              : "Like a movie or rate it four stars or higher to personalize your picks."}
          </p>
        )}
        {view === "Discover" && (
          <>
            <div className="tools">
              <button aria-expanded={tuning} onClick={() => tune(!tuning)}>
                Choose favorite genres · {tastes.data?.length ?? 0}
              </button>
              {tuning &&
                genres.data?.map((g) => {
                  const chosen = tastes.data?.includes(g) ?? false;
                  return (
                    <button
                      key={g}
                      disabled={savingTaste || !tastes.data}
                      aria-pressed={chosen}
                      onClick={async () => {
                        setSavingTaste(true);
                        tasteFailed(false);
                        try {
                          await api(
                            user +
                              "/taste?genre=" +
                              encodeURIComponent(g) +
                              "&selected=" +
                              !chosen,
                            {},
                          );
                          refresh((n) => n + 1);
                          setSlide(0);
                        } catch {
                          tasteFailed(true);
                        } finally {
                          setSavingTaste(false);
                        }
                      }}
                    >
                      {g}
                    </button>
                  );
                })}
            </div>
            {(tasteError || tastes.error) && (
              <p role="alert">Genre preferences unavailable.</p>
            )}
          </>
        )}
        {failed ? (
          <p>
            {semantic
              ? "Semantic search is unavailable. Switch to Title or start the local encoder."
              : "Could not load movies."}{" "}
            <button onClick={() => location.reload()}>Retry</button>
          </p>
        ) : loading ? (
          <p>Loading movies…</p>
        ) : !movies?.length ? (
          <div className="empty">
            <Compass />
            <p>
              {view === "My library"
                ? "Nothing here yet."
                : view === "Explore"
                  ? matches
                    ? "No matches. Try another description, change the genre or reset."
                    : "No matches. Try another title or genre."
                  : hero
                    ? ""
                    : "No picks available yet."}
            </p>
            <button onClick={() => navigate("Explore")}>
              Browse all movies
            </button>
          </div>
        ) : (
          <section className="grid">
            {movies.map((m) =>
              view === "My library" && selected && "added" in m ? (
                <div key={m.id}>
                  {card(m)}
                  <small>
                    {new Date(String(m.added)).toLocaleDateString()}
                  </small>
                </div>
              ) : (
                card(m, view === "Discover")
              ),
            )}
          </section>
        )}
        {view === "Discover" && seed && !!suggestions?.length && (
          <>
            <h2>Because you liked {title(seed)}</h2>
            <section className="grid">
              {suggestions.map((m) => card(m))}
            </section>
          </>
        )}
        {view === "Explore" && search.data && search.data.total > 24 && (
          <div className="pager">
            <button
              disabled={!page}
              onClick={() => {
                setPage(page - 1);
                window.scrollTo(0, 0);
              }}
            >
              Previous
            </button>
            {page + 1} / {Math.ceil(search.data.total / 24)}
            <button
              disabled={(page + 1) * 24 >= search.data.total}
              onClick={() => {
                setPage(page + 1);
                window.scrollTo(0, 0);
              }}
            >
              Next
            </button>
          </div>
        )}
        {enabled && <Credits />}
      </main>
      {!active && feedback}
      <dialog
        ref={dialog}
        aria-labelledby="movie-title"
        onCancel={() => open(undefined)}
        onClick={(e) => {
          if (e.target === e.currentTarget) open(undefined);
        }}
      >
        {active && current && (
          <div className="modal">
            <button
              className="close"
              aria-label="Close"
              onClick={() => open(undefined)}
            >
              <X />
            </button>
            <div className="info">
              <div className="poster">
                <Artwork
                  movie={active}
                  enabled={enabled}
                  detail={details.data}
                />
              </div>
              <div>
                <small>
                  {active.id >= 1500000000 ? "TV series" : "Movie"} ·{" "}
                  {year(active)}
                </small>
                <h2 id="movie-title">{title(active)}</h2>
                <p>{active.genres.join(" · ")}</p>
                <Scores data={details.data} />
                <div className="stars" aria-label="Your rating">
                  {[1, 2, 3, 4, 5].map((score) => (
                    <button
                      key={score}
                      aria-label={"Rate " + score}
                      aria-pressed={current.score === score}
                      disabled={busy}
                      onClick={() => change(active, { score }, "Rating saved")}
                    >
                      <Star
                        fill={
                          score <= (current.score ?? 0)
                            ? "currentColor"
                            : "none"
                        }
                      />
                    </button>
                  ))}
                  <small>
                    {current.score ? current.score + "/5" : "Rate movie"}
                  </small>
                </div>
                <div className="actions">
                  <button
                    className="action"
                    aria-pressed={current.liked}
                    disabled={busy}
                    onClick={() =>
                      change(
                        active,
                        { liked: !current.liked },
                        current.liked ? "Like removed" : "Liked",
                      )
                    }
                  >
                    <Heart
                      size={18}
                      fill={current.liked ? "currentColor" : "none"}
                    />
                    {current.liked ? "Liked" : "Like"}
                  </button>
                  {save(active, true)}
                  <button
                    className="action"
                    disabled={busy}
                    onClick={() =>
                      change(
                        active,
                        { dismissed: !current.dismissed },
                        current.dismissed
                          ? "Restored"
                          : "Hidden from discovery",
                      )
                    }
                  >
                    {current.dismissed ? (
                      <Undo2 size={17} />
                    ) : (
                      <EyeOff size={17} />
                    )}
                    {current.dismissed ? "Restore" : "Hide"}
                  </button>
                </div>
              </div>
            </div>
            {details.error ? (
              <p>Movie details are unavailable.</p>
            ) : (
              <MovieExtras
                enabled={enabled}
                data={
                  details.data && {
                    ...details.data,
                    kind:
                      active.kind ?? (active.id >= 1500000000 ? "tv" : "movie"),
                  }
                }
              />
            )}
            {active.id >= 1500000000 && (
              <Episodes
                key={active.id}
                movie={active}
                media={details.data}
                changed={() => refresh((n) => n + 1)}
              />
            )}
            <Organize
              key={active.id}
              movie={active}
              media={details.data}
              shelf={shelf}
            />
            <h3>More like this</h3>
            {similar.error ? (
              <p>Could not load similar titles.</p>
            ) : !similar.data ? (
              <p>Loading…</p>
            ) : similar.data.length ? (
              <div className="grid">{similar.data.map((m) => card(m))}</div>
            ) : (
              <p>No similar movies yet.</p>
            )}
            {feedback}
          </div>
        )}
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
