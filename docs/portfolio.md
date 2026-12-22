# DiscoverIQ engineering notes

[Demo video](demo/walkthrough.webm) · [Feature guide](features.md) · [Service architecture](../README.md)

The demo uses fictional titles, synthetic ratings and original artwork. It exercises the application without publishing a personal profile, provider artwork or dataset rows.

## Data model

```mermaid
erDiagram
    USERS ||--o| PROFILES : names
    USERS ||--o{ RATINGS : submits
    MOVIES ||--o{ RATINGS : receives
    USERS ||--o{ PREFERENCES : sets
    MOVIES ||--o{ PREFERENCES : receives
    PROFILES ||--o{ COLLECTION_ITEMS : organizes
    MOVIES ||--o{ COLLECTION_ITEMS : appears
    PROFILES ||--o{ FAVORITES : follows
    USERS ||--o{ TASTE : chooses
    GENRES ||--o{ TASTE : selected
    GENRES ||--o{ MOVIE_GENRES : categorizes
    MOVIES ||--o{ MOVIE_GENRES : has
    MOVIES ||--o| MOVIE_IDENTITIES : maps
    MOVIES ||--o| RELEASE_INFO : describes
    MOVIES ||--o{ CHARTS : ranks
    MOVIES ||--o{ NEIGHBORS : seeds
    MOVIES ||--o{ CONTENT_NEIGHBORS : seeds
```

## Design decisions and interview questions

**How does a new profile get recommendations?** Popularity breaks ties. Chosen genres add 0.12 each. Positive history contributes precomputed collaborative edges, with content edges weighted at 0.15 for the hybrid experiment. Hidden and low-rated seeds contribute negative weights. After three recommendations sharing the first alphabetic genre, a growing penalty encourages variety. This cheap heuristic can misrepresent multi-genre films.

**What happens during a refresh?** The importer collects remote details before taking a PostgreSQL transaction lock. A transaction replaces chart membership, reuses TMDB identities and advances the serving revision. The identity index supports matching original movies before allocating a billion-offset identifier. Chart removal never cascades into feedback. The semantic index is a startup snapshot, so restart it after a bulk update.

**Where is consistency important?** Rating and preference changes are stored locally. Cache keys include feedback and graph revisions. Optional event delivery uses the [outbox](stream.md). Lists and favorite people use direct SQL and are outside the interaction event stream. Watched changes invalidate the feed. Profile separation is a usability feature with no security boundary.

**What would break at larger scale?** A full pairwise collaborative matrix grows quadratically. Candidate generation could move to blocked sparse products or approximate retrieval, with recall checked against the exact baseline. The current library response loads the entire personal collection. Add cursor pagination and an index on profile and descending date before supporting large shared libraries.

## Ranking measurements

Run `python -m discoveriq evaluate -k 10` from recommendations on MovieLens 1M. Chronological partitions held 800,164 training, 100,024 validation and 100,021 test ratings. The test window had 1,188 users with at least one relevant rating.

| Model | Validation NDCG@10 | Test NDCG@10 | Test recall@10 | Test catalog coverage |
| --- | ---: | ---: | ---: | ---: |
| Item collaborative filtering | 0.2660 | 0.2467 | 0.0632 | 5.97% |
| Hybrid with genre similarity and negative feedback | 0.2597 | 0.2325 | 0.0604 | 9.68% |

Collaborative filtering won validation. The hybrid offered wider coverage at lower accuracy. The offline hybrid uses genre vectors and full similarity rows. It cannot measure the effect of online dismissal, explicit onboarding, truncated graphs, semantic edges or variety adjustments. These results do not establish an online engagement improvement.

## Local HTTP timings

Run `python performance/local.py` from the repository with the Python dependencies installed. One Windows loopback run used the packaged Spring application, 5,121 movies, PostgreSQL and no Redis. One client reused its connection, discarded five warm-ups per route and measured 50 sequential requests per route. Values are milliseconds including transfer. The 95th percentile uses nearest rank.

| Request | Median | p95 |
| --- | ---: | ---: |
| First 24 movies | 18.0 | 26.0 |
| Title substring star, newest first | 8.5 | 11.3 |
| First profile, 25 recommendations | 29.8 | 42.0 |

These are single-client measurements. Machine load, feedback and catalog size affect them. Use the [k6 workload](../performance/README.md) to investigate concurrency. External media and generation are outside these measurements.

## Résumé draft

- Built a local movie discovery app with React, Spring Boot, PostgreSQL and Python, integrating recommendation graphs, semantic retrieval and optional local model explanations.
- Evaluated five ranking methods on one million chronological ratings and quantified the trade-off between catalog coverage and ranking accuracy.
- Added repeatable catalog updates, transactional feedback, optional Redis and Kafka integration, and synthetic browser tests in GitHub Actions.
