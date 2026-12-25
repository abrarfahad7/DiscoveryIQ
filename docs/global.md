# Phase 15 · Local movie and TV catalog

## On the prepared PC

Start the [Windows launcher](local.md), then open [DiscoverIQ](http://127.0.0.1:5173). Explore offers movie and TV filters, country and language selectors and regional shortcuts. The labels are practical filters. For example Bollywood uses Hindi-language movies and K-drama uses Korean-language TV series tagged Drama.

Title search covers stored display names, original names and available aliases. A pause on an unmatched title can send the title to TMDB. Clear **Send missing titles to TMDB** to disable this in the current browser. The separate natural language assistant stays local. A title lookup stores up to ten dated, non-adult matches. Remote matches appear as separate buttons. Open one for full details.

**Rating, duration & streaming** includes a button to fetch more candidate metadata from TMDB. Each press checks a further page per selected format. Final filtering stays local. International details and US streaming filters can be incomplete. Provider data comes from JustWatch via TMDB and may change. Watching a trailer opens an external link. DiscoverIQ does not download films or episodes.

For a series, open its details and use the season buttons. Each season is requested on demand and cached for a day. Mark individual episodes watched or undo them. My library shows the last watched episode and the count per series. A checkmark tracks completion, not playback time. Profile names separate libraries on this PC without authentication.

## Reproduce the setup

1. Complete [local setup](../README.md#local-setup) and run Flyway through V13. Load MovieLens 1M and publish the original collaborative graph. For existing catalogs keep the same database. Back it up with pg_dump first.
2. In recommendations install the Python 3.12 dependencies with `python -m pip install -r semantic.txt`. Set the database environment and supply TMDB_READ_TOKEN privately to both the Spring and Python processes. The prepared launcher uses Windows-protected storage. Run the [original identity audit](tmdb.md) before expansion to avoid duplicates.
3. Run `python -m discoveriq.world --target 100000`. Imports use language and year windows. The target counts all local titles including existing records. A batch can overshoot. Run the same command to resume after interruption. Raising the target consumes remaining source pages, which are finite. This is a selection of titles rather than a complete TMDB mirror.
4. Set DISCOVER_CACHE to a private local folder, then optionally run `python -m discoveriq.embeddings` before starting the encoder. The prepared PC uses %LOCALAPPDATA%/DiscoverIQ/index. The first pass takes several minutes and downloads a pinned multilingual model. Restart the encoder after changing Python code.
5. From recommendations run `python -m uvicorn discoveriq.semantic:app --host 127.0.0.1 --port 8001 --no-access-log`. Check /health for the vector engine and title count. Spring remains the browser API. Do not publish these unauthenticated services.

## Updates, storage and trade-offs

The encoder checks for overdue work at startup and hourly while running. Daily updates replace nine chart selections and retrieve up to five pages per format per missed week. **Refresh catalog** runs that check immediately. The weekly job refreshes up to 300 prioritised titles with full credits, alternative names and US streaming lists. Returning to a season reloads its episode metadata after the cache expires. Refreshes never mark episodes watched. An advisory lock prevents simultaneous scheduled updates. Failures leave the last committed data available.

TMDB IDs are scoped by format. New local IDs use one billion plus the provider movie ID or 1.5 billion plus the series ID. Original MovieLens keys and user feedback stay unchanged. The original 1M offline experiment excludes both new ranges. Online recommendations use stored credits, language, popularity, taste and semantic matches. The ranker diversifies a pool of 500 candidates. The approximate graph can miss matches.

PostgreSQL stores titles, summaries, links, metadata, ratings and progress. The local SQLite cache stores 384-dimensional vectors and text digests. The running encoder keeps a search index in RAM. The browser requests visible poster images directly from TMDB and manages its own cache. There is no application-enforced 500 MB browser cache. Keep database files, provider credentials, generated indexes and real title records out of Git. The Windows development tools and repository may be in a synced folder. Use a private path outside synced folders for DISCOVER_CACHE and PostgreSQL.

## Verify

Run Maven clean verify, the [Python suites](../recommendations/README.md) and the [synthetic Chrome tests](../frontend/README.md). Do not run browser fixtures against a personal database.

- GET /api/movies?kind=tv&language=ko&genre=Drama
- GET /api/movies?shelf=series
- PUT /api/lookup with a JSON text field for explicit online lookup
- PUT /api/expand with JSON fields such as kind, language, status and page
- GET /api/users/10001/series and /api/users/10001/series/{id}/{season}
- PUT /api/users/10001/series/{id}/{season}/{episode} with a boolean watched field
- PUT /api/refresh to request synchronization and GET /api/refresh to see its state
