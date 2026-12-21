# hybrid-v1

Use My library → Switch demo profile. Demo 10001 (odd) receives collaborative + 0.15 × semantic weight. Demo 10002 (even) receives collaborative only. Each has independent history and cache keys. Seed both with the same likes to compare. Without published content edges the arms coincide. The allocation is fixed for demonstration and not a statistically randomized trial.

A Discover card counts when at least half intersects the viewport. Opening its details also counts as an impression if the visibility event was lost. The client sends a fresh request UUID per feed response. Carousel movement reuses that UUID. The server derives the arm and merges delayed or repeated writes by user, movie and UUID with a monotonic click flag. Search, related titles and library visits do not count. The browser is trusted and telemetry is best-effort. Occlusion, background tabs and dropped network requests can bias results.

GET /api/experiments/hybrid-v1?days=30 returns profile counts, impressions, opens and opens divided by impressions per observed arm. Window boundaries use first recorded impression time. GET /api/analytics/delivery reports outbox, delivered and consumed totals. Dashboard data comes directly from PostgreSQL so it also works offline from Kafka.

Use synthetic profiles only. Do not claim lift from two demo users. Before real enrollment add authentication, consent, retention, randomized allocation and a predeclared analysis plan with user-level confidence intervals. Use a new experiment name when changing weights or allocation.
