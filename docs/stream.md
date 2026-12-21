# Feedback delivery and caching

Start PostgreSQL, Kafka and Redis with `docker compose --profile stream up -d --wait`. Set EVENTS_ENABLED=true and CACHE_ENABLED=true before starting the host JVM. Defaults are false. Ports are loopback-only. This is a single-node development setup without broker authentication or HA.

Flyway V3 records every accepted demo rating or preference write (including repeated submissions) with its database transaction. The outbox is the durable source. A relay sends the event ID keyed by user to discoveriq.interactions.v1 and marks it sent after acknowledgment. A crash can resend a batch. The analytics consumer deduplicates by primary key. Payloads stay in PostgreSQL. A consumer needs access to the same database. Use a fresh Kafka volume or topic for an unrelated database. Monitor pending and processed counts. Establish retention before multi-user operation. Disabled delivery intentionally retains the backlog.

Redis stores ranked lists for three minutes. Keys include random model and user revisions changed within the publishing and feedback transactions. Old keys expire, so delayed Kafka messages cannot reintroduce a stale feed. A cache miss or outage uses SQL. Keep the cache off for an empty catalog and publish the model after importing. CI verifies the async receipt count and Redis entries after browser feedback.
