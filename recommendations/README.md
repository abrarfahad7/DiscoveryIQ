# Offline recommendations

For Phase 3, run `python -m discoveriq.publish` after Flyway V2 and MovieLens ingestion. Unlike the read-only evaluation commands this replaces the serving tables. The [serving guide](../frontend/README.md) describes truncation and feedback semantics.

Use Python 3.12 and the [Phase 1 setup](../README.md) to start PostgreSQL, export the same POSTGRES_USER, POSTGRES_PASSWORD and optional DB_PORT, run Maven verification and import MovieLens. Observe the [GroupLens research terms](https://files.grouplens.org/datasets/movielens/ml-1m-README.txt). Keep predictions local. The Java web server can be stopped.

From this directory in PowerShell run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
$env:POSTGRES_DB = 'discoveriq_test'
python -m unittest discover -s integration -v
$env:POSTGRES_DB = 'discoveriq'
python -m discoveriq recommend 10001 --model item_cf -k 10
python -m discoveriq similar 1 -k 10
python -m discoveriq evaluate -k 10
```

On Linux or macOS use `source .venv/bin/activate` and `export POSTGRES_DB=discoveriq_test` then `export POSTGRES_DB=discoveriq`. Unit tests use synthetic arrays. Integration tests create and remove an isolated schema in the migrated test database. Only the three CLI commands require imported data. All commands print JSON results for successful rankings or evaluation. K ranges from 1 to 100.

## Ranking choices

A single read-only repeatable-read transaction fetches catalog metadata and timestamped events. The reader maps sparse movie IDs to ordered columns. Only recommend includes demo users, so rating changes appear on the next run. Unknown positive user IDs simulate new users. Every model excludes previously rated movies, including dislikes. Ties use descending rating count then ascending movie ID.

| --model | Ranking rule |
| --- | --- |
| popularity | Number of ratings from the training window |
| bayesian | (Sum of scores + 50 × training mean) / (count + 50). The prior moderates small samples. |
| genre | Unit-length genre vectors weighted by score minus three form a user profile. Rank by cosine to the profile. Dislikes subtract weight. |
| item_cf | Sum of item similarities to movies rated at least four. Each similarity is cosine between binary fan vectors times shared fans / (shared fans + 10). |

The prior and overlap constants are fixed heuristics. Zero profiles or no likes produce popularity order. Similar movies use positive collaborative similarity, falling back to genre cosine if there are no shared fans. The seed and zero matches are omitted.

NumPy keeps the user-by-item matrix and lazy item-by-item similarity matrix in memory. Storage grows as O(users × movies + movies²). This fits MovieLens 1M. At larger scale consider sparse top-neighbor storage and periodic precomputation. Rebuilding on every invocation is suitable for offline experiments. No new HTTP service, migrations or continuous worker are required.

## Protocol

Use global chronological 80/10/10 splits. Move all records tied at a boundary into the later window. Select the highest macro validation NDCG@K, resolving ties in table order. Refit on train plus validation and report the four fixed comparators on test. The complete static movie catalog is assumed available throughout because historical availability is unknown. There is no negative sampling or within-window updating.

For each user with at least one held-out score of 4 or 5, count these movies as relevant. Precision divides hits by K even for short lists. Recall divides hits by relevant count. Binary NDCG uses 1/log2(rank + 1) discounts normalized by the ideal top K. Average these metrics equally over eligible users. Coverage is the fraction of all catalog movies appearing in any top K. Warm users have at least one training rating. Cold users have none. Unobserved movies earn no credit even though users may like them.

## MovieLens 1M reference run

800,164 training ratings, 100,024 validation ratings and 100,021 test ratings. Validation begins 2000-12-02 14:52:18 UTC and test begins 2000-12-29 23:43:34 UTC. Item CF won validation with NDCG@10 of 0.2660. Test metrics across 1,188 eligible users follow.

| Model | Precision@10 | Recall@10 | NDCG@10 | Coverage@10 |
| --- | ---: | ---: | ---: | ---: |
| Popularity | 0.1918 | 0.0525 | 0.2070 | 3.79% |
| Bayesian | 0.1258 | 0.0337 | 0.1379 | 1.96% |
| Genre | 0.0813 | 0.0195 | 0.0856 | 26.91% |
| Item CF | 0.2246 | 0.0632 | 0.2467 | 5.97% |

For 1,159 warm test users, item CF achieved 0.2414 NDCG@10 versus 0.2007 for popularity. Both achieved 0.4588 for the 29 cold users because the fallback was identical. Validation included 611 cold users out of 1,103, so the cohort mix shifted substantially. These observational results do not establish online engagement or statistical significance. Avoid tuning against this test window.

Dataset citation: F. Maxwell Harper and Joseph A. Konstan (2015), [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872).
