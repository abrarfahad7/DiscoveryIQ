# DiscoverIQ

Personal movie and TV discovery with local recommendations. Browse personalized recommendations, search with natural language, compare similar movies and maintain independent libraries for named profiles. The application runs locally. No AWS account, public deployment or external inference API is needed.

![DiscoverIQ with synthetic movies and original fallback art](docs/demo/discover.jpg)

[Watch the synthetic walkthrough](docs/demo/walkthrough.webm) · [Dark mode](docs/demo/detail.jpg) · [System design, evaluation and interview guide](docs/portfolio.md)

[Local hosting](docs/local.md) · [Web application](frontend/README.md) · [Ranking evaluation](recommendations/README.md) · [Performance](performance/README.md)

```mermaid
flowchart LR
  UI[React] --> API[Spring Boot]
  API --> DB[(PostgreSQL)]
  API --> Encoder[FastAPI and MiniLM]
  Encoder --> DB
  Encoder -. local explanation .-> Ollama
  Refresh[Catalog refresh] --> DB
  Refresh -.-> TMDB
  API -. movie details .-> TMDB
  Batch[Python offline ranker] --> DB
  API -. cache .-> Redis
  DB -. outbox .-> Relay[Spring relay]
  Relay -.-> Kafka
  Kafka -. receipts .-> DB
  API -. OTLP .-> Collector
  Collector --> Prometheus
  Collector --> Jaeger
  Grafana --> Prometheus
  Grafana --> Jaeger
```

The offline ranker selected collaborative filtering on validation data. On the MovieLens time-based test split, its NDCG@10 was 0.2467 versus 0.2070 for popularity. These are offline results for the full ranker. The serving graph is bounded, and the hybrid arm is experimental.

## Movie details

[Connect TMDB](docs/tmdb.md) for posters, backdrops, descriptions, cast, trailer links and TMDB audience scores. The provider is optional. MovieLens community averages and personal ratings work locally without a token.

## Layout and design

- `backend/` contains the Java 21 Maven application, Flyway migrations and tests.
- `frontend/` contains React, TypeScript, Vite, original SVG illustrations and Playwright tests.
- `recommendations/` reads PostgreSQL snapshots with Python 3.12. See its [setup, commands and benchmark](recommendations/README.md).
- `compose.yaml` and `infra/init.sql` provision PostgreSQL 17 and a separate test database.
- `.github/workflows/ci.yml` builds and tests with synthetic fixtures on pushes and pull requests.

HTTP clients call one Spring Boot process backed by PostgreSQL. A read-only JPA view assembles ordered genres without lazy serialization. JDBC handles atomic rating upserts and PostgreSQL COPY. The application returns DTOs and Spring Problem Details for validation and missing resources. No broker or cache is needed to keep these writes visible.

Movie IDs are source IDs. Genre membership and ratings have composite keys. Reverse indexes support genre and movie lookups. Literal substring search scans a small catalog. Popularity counts current ratings per movie, breaking ties by ascending ID. This deliberately favors exposure over quality and aggregates on demand. Measure these queries before adding trigram indexes or summary tables.

## Local setup

Install JDK 21, Maven 3.9, Node 24, Python 3.12 and Docker with Compose v2. Run in PowerShell from the repository root. Compose reads environment variables. For persistent settings copy .env.example to .env and fill in a random password before the first start. Keep that file private. The host JVM needs the same variables exported.

```powershell
Copy-Item .env.example .env -NoClobber
# Set POSTGRES_PASSWORD in .env to a unique random alphanumeric value, then run
Get-Content .env | ForEach-Object {
    $key, $value = $_ -split '=', 2
    Set-Item "Env:$key" $value
}
docker compose up -d --wait
Set-Location backend
npm --prefix ../frontend ci
npm --prefix ../frontend run build
mvn -B -Plocal-ui clean verify
java -jar target/discoveriq-0.1.0.jar --spring.main.web-application-type=none --movielens.enabled=true
Set-Location ../recommendations
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r semantic.txt
python -m discoveriq.publish
Set-Location ../backend
java -jar target/discoveriq-0.1.0.jar
```

Open [DiscoverIQ](http://127.0.0.1:8080). For [natural-language search](docs/search.md), open a second terminal with the same database environment, change to recommendations and run `.\.venv\Scripts\python.exe -m uvicorn discoveriq.semantic:app --port 8001 --no-access-log`. For frontend development, use `npm run dev` inside frontend. See the [frontend guide](frontend/README.md) for model refresh, feedback rules and browser tests. Keep the local servers private.

In Bash export the same variables with `set -a && source .env && set +a`, then use the commands above starting at Docker, replacing Set-Location with cd and the activation command with `source .venv/bin/activate`. Reuse the original password for an existing volume. Stop Java with Ctrl+C and run `docker compose down` from the root to retain data. Without Docker, provide PostgreSQL 17 on localhost with databases discoveriq and discoveriq_test owned by POSTGRES_USER. Set DB_PORT if needed. Flyway migrates each database on startup. Tests roll back their fixtures.

## Data and permissions

Review the [MovieLens 1M terms](https://files.grouplens.org/datasets/movielens/ml-1m-README.txt) before importing. Use for research only. Redistribution requires separate permission. Commercial or revenue-generating use requires prior GroupLens faculty permission. Do not imply endorsement. Acknowledge use in publications and cite F. Maxwell Harper and Joseph A. Konstan (2015), [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872). Keep the dataset, database and populated API private. The server binds to loopback and has no authentication.

The one-shot command downloads the [official archive](https://grouplens.org/datasets/movielens/1m/) into backend/data/ml-1m.zip and verifies SHA-256 before processing. If TLS fails, obtain the archive through a trusted connection and place it there or supply `--movielens.archive=/path/to/ml-1m.zip`. Do not disable certificate checks. A checksum error requires replacing the cached file.

The importer stages Latin-1 records in temporary tables under a transaction lock, checks row counts and inserts missing keys. It discards user demographics. Repeat the import command to check that the log reports zero new ratings. Expect 3,883 movies, 6,040 source users and 1,000,209 source ratings plus demo users 10001 and 10002. Existing rows are preserved, so rerunning does not repair modified records.

## HTTP examples

Run in another PowerShell window. Pages start at 0, size defaults to 20 and caps at 100. Title matches a case-insensitive substring and genre matches a whole genre ignoring case. Only local profiles, including the initial demos 10001 and 10002, accept writes. PUT replaces the score from 1 to 5.

```powershell
$api = 'http://127.0.0.1:8080/api'
Invoke-RestMethod "$api/movies?page=0&size=10"
Invoke-RestMethod "$api/movies/1"
Invoke-RestMethod "$api/movies?title=toy&genre=Comedy"
Invoke-RestMethod "$api/movies/popular?limit=5"
Invoke-RestMethod "$api/users/10001/ratings/1" -Method Put -ContentType application/json -Body '{"score":4}'
Invoke-RestMethod "$api/users/10001/ratings"
```

## Implementation milestones

1. Catalog, ingestion, REST and baseline CI
2. Offline ranking baselines, collaborative filtering and evaluation
3. React, TypeScript and Vite discovery interface and interactions
4. [Kafka interaction events and Redis caching](docs/stream.md)
5. [Semantic retrieval with embeddings and pgvector](docs/search.md)
6. [Experiments and analytics](docs/experiments.md)
7. [OpenTelemetry, Grafana, expanded tests and k6](docs/observability.md)
8. [Local deployment](docs/local.md), [benchmarks](performance/README.md) and documentation
9. TMDB identity matching, night theme, sorting and year filters
10. Local catalog expansion, regional filters and scheduled-on-start chart refresh
11. Favorite genres, negative feedback, diversity and hybrid evaluation
12. Local conversational search and optional Ollama explanations
13. Watched history, named profiles, lists, favorite people and streaming availability
14. Reproducible timings, design diagrams and [portfolio notes](docs/portfolio.md)
15. [Global catalog, multilingual search, episode progress and updates](docs/global.md)
16. [Local contextual search, theme expansion and reranking](docs/search.md)

See [the local feature guide](docs/features.md) for setup, privacy boundaries and API examples.
