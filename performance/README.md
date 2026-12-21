# Local API baseline

Windows, Java 21, PostgreSQL 17.5, k6 1.3.0, MovieLens 1M, published collaborative and semantic graphs. Four virtual users with 100 ms think time, five seconds of warmup followed by one 30-second measurement per build. Redis, Kafka, telemetry and TLS were off. The test rotates evenly through feed, title search, similar and detail endpoints over loopback. See [operations](../docs/observability.md) for execution.

| Metric | Before | After |
| --- | ---: | ---: |
| Requests | 1024 | 1148 |
| Failed requests | 0 | 0 |
| Overall p95 | 60.08 ms | 7.98 ms |
| Recommendations p95 | 63.88 ms | 8.81 ms |
| Title search p95 | 5.89 ms | 5.43 ms |
| Similar p95 | 5.20 ms | 4.70 ms |
| Detail p95 | 3.70 ms | 3.51 ms |

EXPLAIN ANALYZE showed a parallel Gather on the fallback votes aggregation despite an empty branch when published counts existed. Spring now selects between two constant SQL fragments before running the ranking query. This costs one small lookup on a cache miss but avoids unused parallel worker startup. The API tests exercise both paths.

This comparison is a local diagnostic, not a capacity estimate. Hardware, query shape, profile history, catalog, JVM warmup and concurrent activity affect timings. The short CI run uses a synthetic fixture and optional services to catch integration failures. Do not compare its throughput with this table.
