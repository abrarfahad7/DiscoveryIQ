# Local operations

Run `docker compose --profile stream --profile monitor up -d --wait` and set TELEMETRY_ENABLED=true, EVENTS_ENABLED=true and CACHE_ENABLED=true on the Spring process. These are independent switches. Without Docker keep them off. Spring Actuator serves /actuator/health. The collector receives OTLP/HTTP on 4318 and forwards traces to Jaeger and metrics to its Prometheus exporter. Spring sends metrics every ten seconds. Set TRACE_SAMPLE=1.0 for local troubleshooting (default 0.1).

- Grafana http://127.0.0.1:3000/d/discoveriq shows feed requests, cache outcomes, request duration and JVM memory. Generate requests for at least a minute to populate rate charts.
- Jaeger http://127.0.0.1:16686 shows sampled requests for discoveriq. Prometheus http://127.0.0.1:9090 lists collector metrics.
- Inspect /api/analytics/delivery for queue backlog. Check Kafka connectivity when pending grows. Compare delivered and processed after draining. Redis read failures trigger an SQL fallback. Cache health may be down during this fallback.
- Run `k6 run performance/discovery.js` against an imported local API. BASE_URL, VUS, DURATION and TERM override loopback destination, concurrency, run length and title text. All four routes must return nonempty bodies. The thresholds are development gates, not service commitments.

Use synthetic traffic for telemetry. Traces can contain request metadata. Bindings, viewer access and single-node defaults are for a private development machine. Stop the optional services with `docker compose --profile stream --profile monitor down`. Do not use -v on a database you want to keep.
