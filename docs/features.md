# Local feature guide

For Phase 15 use [global setup](global.md) instead of the historical catalog refresh steps below.

Start with [local setup](../README.md#local-setup), migrations through V9 and the [Python dependencies](../recommendations/README.md). Use the same database settings in the app and Python processes. Keep the database, downloads and tokens outside the repository. The app has no authentication. Anyone with access to this loopback app can open any profile.

## A first session

1. In **My library**, type a new profile name and choose **Create or open**. Bookmark the resulting URL. Existing names reopen that profile.
2. Choose favorite genres on **Discover**. A like or a rating of four or five supplies positive evidence. Hide, rate low or mark watched to remove a title from the main feed. A save alone keeps a movie eligible.
3. Use **Explore → Title** for release, country, original language and chart filters. Charts preserve provider order. Switch to **Natural language** to ask “funny after 2010”, followed by “above 7”. The separate search bar uses the same contextual ranking and supports paging.
4. Open a movie to mark it watched, create a list or toggle list membership. Watched stores one timestamp per movie. Removing the last item removes an empty list. Actors and directors are keyed by role and display name, so namesakes can coincide.
5. Subscription listings use the selected region, initially US. Data from JustWatch via TMDB can be delayed or incomplete. Use the link in details to verify. No purchase or playback is initiated by the app.

## Optional catalog refresh

Connect [TMDB](tmdb.md) and run the original catalog audit before expansion to minimize duplicates. From recommendations with TMDB_READ_TOKEN and AUDIT_DIR set privately, run

```shell
python -m discoveriq.releases --modern 1200
python -m discoveriq.releases --backfill
python -m discoveriq.releases --daily
```

The first command streams the checksum-verified [MovieLens 32M archive](https://files.grouplens.org/datasets/movielens/ml-32m-README.html) to count votes and select popular titles from 2000 onward beyond the original ID range. It imports no new rating histories. TMDB details must agree with the linked IMDb ID. Observe GroupLens terms and credit Harper and Konstan (2015), [The MovieLens Datasets](https://doi.org/10.1145/2827872). Never publish the archive, mappings or local catalog.

The backfill command retrieves missing facts for verified identities in batches of 100. Reruns skip completed movies. It leaves chart positions and profile data untouched.

The former Phase 10 launcher checked chart freshness on start with a token. Other installations can run the daily command on startup. It refreshes the first page of each chart when stale. Upcoming excludes titles already released by their primary date and may be empty. Old titles remain available to lists. Rerun the modern command for a new metadata snapshot. Language, country and TMDB score filters only include records with imported facts. Live details may be newer. Restart the semantic service after catalog updates so its index includes added titles.

## Local assistant

Start Ollama on 127.0.0.1 port 11434 with OLLAMA_NO_CLOUD=1, pull qwen2.5:1.5b once and set LOCAL_CHAT=1 before starting the FastAPI encoder. The prepared Windows launcher checks for .tools/ollama/ollama.exe alongside the repository and uses the models directory under the local DiscoverIQ data folder. Keep the model files out of Git.

The last four prompts travel to Spring and FastAPI on loopback. The encoder ranks local titles, genres, indexed plots and related keywords. See [contextual search](search.md). Simple English rules support one genre or mood, after/since/before years and TMDB score thresholds. Reset to replace an earlier genre. Scores are out of ten, distinct from MovieLens ratings. IMDb scores are unavailable. The model explains the first match using the available summary. It may make mistakes. Without Ollama the same matches have a fixed explanation. Without the encoder use Title search. TMDB, poster images, external trailer links and initial downloads require network access.

## API examples

Examples assume a running packaged app and a local test profile. PUT requests change that profile.

```powershell
$api = 'http://127.0.0.1:5173/api'
Invoke-RestMethod "$api/movies?since=2010&sort=recent&language=en&country=US"
Invoke-RestMethod "$api/movies?shelf=trending"
Invoke-RestMethod "$api/assistant" -Method Put -ContentType application/json -Body '{"text":"funny after 2010 above 7"}'
Invoke-RestMethod "$api/profiles"
Invoke-RestMethod "$api/users/10001/taste?genre=Comedy&selected=true" -Method Put
Invoke-RestMethod "$api/users/10001/library/1" -Method Put -ContentType application/json -Body '{"label":"Watched","selected":true}'
Invoke-RestMethod "$api/users/10001/library"
Invoke-RestMethod "$api/users/10001/people" -Method Put -ContentType application/json -Body '{"role":"Director","name":"Example","selected":true}'
```
