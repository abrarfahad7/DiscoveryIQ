# DiscoverIQ web application

Follow the [root setup](../README.md) for PostgreSQL, Java 21 and the Python 3.12 publisher. Install Node 24 and run `npm ci`, then `npm run dev` here. Open http://127.0.0.1:5173. Vite proxies /api to Spring on 127.0.0.1:8080. Set API_ORIGIN before startup to override that destination. Keep database credentials out of browser variables. Switch between local profiles 10001 and 10002 from My library. See [experiment rules](../docs/experiments.md) and [semantic search](../docs/search.md). There is no authentication.

Use Discover for a rotating selection of the first five picks and a grid of remaining picks. Explore supports natural language, literal title searches, a genre filter and pages of 24. Open a movie to rate, like, save, hide or follow related titles. My library groups saved, liked, rated and hidden movies. Open a hidden title to restore it. [TMDB](../docs/tmdb.md) supplies optional posters and backdrops. Original illustrations remain available when an image cannot be loaded.

## Serving model

1. Python reads a consistent snapshot of non-demo ratings and trains the Phase 2 item-based collaborative filter.
2. Run `python -m discoveriq.publish` from recommendations after initial import or changes to source ratings. A single transaction replaces movie_stats and neighbors with source popularity counts and at most 200 positive edges per movie. A publisher lock prevents interleaved writes. The composite neighbor key supports seed lookups. PostgreSQL readers see the previous graph until commit.
3. Spring adds optional semantic weights in the hybrid arm and sums matching edges from distinct liked or highly rated seeds (4–5 stars). A like is independent of a numeric rating. A dismissed seed contributes nothing. Rated, liked and dismissed titles are excluded from the feed. Saving is independent. Popularity and movie ID break ties. Movies without matching edges fill remaining slots in popularity order. An unpublished model falls back to live rating counts and genre-based similarity.
4. After a successful write React refreshes the affected view. No retraining or Python process is required when the demo user gives feedback. Hidden titles remain reachable through search and similar movies.

This trades exact all-pairs scoring for bounded fan-out. On the Phase 2 validation fold (1,103 eligible users), full item CF scored 0.265995 NDCG@10 and the 200-neighbor graph scored 0.265015. The published full-source graph has 697,178 directed edges. These measurements exclude demo feedback. Reproduce the validation comparison from recommendations with this Python snippet.

```python
from discoveriq.data import load
from discoveriq.evaluate import benchmark, split
from discoveriq.model import Ranker
from discoveriq.publish import truncate

data = load()
train, validation, _ = split(data.events)
model = Ranker(data.features, train)
print(benchmark(model, validation, 10)["item_cf"]["all"])
truncate(model)
print(benchmark(model, validation, 10)["item_cf"]["all"])
```

## REST additions

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/genres | Available genre names |
| GET | /api/users/10001/recommendations?limit=25 | Ranked picks with a personalized flag per movie |
| GET | /api/movies/1/similar?limit=6 | Collaborative or genre neighbors |
| GET | /api/users/10001/preferences?page=0 | Up to 100 active preferences or ratings per page |
| PUT | /api/users/10001/preferences/1 | Replace all three flags with a body such as `{"liked":true,"saved":false,"dismissed":false}` |

Both limits accept 1–100. The existing PUT rating endpoint accepts a score from 1 to 5. The client loads all preference pages for the small demo library. Multi-device concurrency and large library optimization remain future work.

## Verification

Run `npm run build` for strict TypeScript checks and the production bundle. Serve the resulting dist directory behind a same-origin /api proxy if hosting locally without Vite.

The [workflow](../.github/workflows/ci.yml) exercises a real Spring Boot API and PostgreSQL with synthetic movies. Use a fresh, disposable discoveriq_test database with migrations applied by Maven verification. Never run the fixture against a personal database. Set POSTGRES_DB=discoveriq_test for both the publisher and Java. Load tests/catalog.sql with psql, publish from recommendations, then start the packaged Spring application with --server.port=18872. With Chrome installed set CHROME_CHANNEL=chrome and run `npm test` in frontend. Playwright starts its own Vite process on 5174. Recreate the disposable test database before repeating the fixture. CI discards its entire database volume after the run.
