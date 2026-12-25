# DiscoverIQ contributor instructions

Phase 16 keeps contextual queries on loopback. Avoid title-specific boosts. Test both search routes and format filters with synthetic fixtures, then run any personal search checks locally without committing queries, provider responses or indexes.

Phase 15 keeps movie and TV provider IDs distinct. Preserve the legacy keys and use the global catalog worker for synchronization. Never run the legacy movie-only chart refresh over mixed charts. Use only synthetic titles in CI and keep assistant queries local.

Phases 9–14 run locally. Never expose the assistant, profile APIs or model server publicly. Use only local models. Keep personal data and downloaded media out of demo assets. Exclude the billion-plus ID range from MovieLens training and keep audit writes limited to the original catalog.

Phase 9 adds optional TMDB enrichment. Keep the token server-side, maintain attribution and fallback artwork, and use only synthetic API responses in tests.

Phases 4–8 are approved. Phase 8 is local only. Do not provision cloud hosting or publish a live environment. Build frontend/dist before packaging Spring with -Plocal-ui. Keep the personal PostgreSQL cluster outside the repository and preserve existing feedback. Keep optional service profiles independently switchable. Test each integration with synthetic data in CI.

- Keep the Java 21 Spring Boot application as one deployment. Group related use cases together. Introduce services, queues, caches or vector storage only with an approved milestone and a documented reason.
- Use immutable DTOs at the HTTP boundary, explicit validation, bounded pages, deterministic sorts and Problem Details errors. Use constructor injection and parameterized SQL. Keep multi-step changes transactional.
- Append Flyway migrations under backend/src/main/resources/db/migration. Never edit a migration once shared. Explain indexes against actual query patterns.
- Run Maven clean verify from backend with a disposable discoveriq_test PostgreSQL database. Add focused unit tests and PostgreSQL integration cases for changed behavior, including invalid input. Never skip failures. For importer changes run twice and verify counts and preservation of demo ratings.
- Keep credentials, datasets, derived user data, logs and employer material out of Git. Use synthetic test data. Follow GroupLens terms in README. Keep unauthenticated APIs local.
- Update README for setup, API and architecture changes. Report actual test outcomes and limitations. Use scoped commits, preserve unrelated changes and never force-push.
- Phase 2 is approved. Keep offline experiments under recommendations/. Run the Python unit and PostgreSQL integration commands in its README. Exclude demos from benchmarks, preserve time boundaries and select on validation only. Do not commit raw predictions or user histories.
- Phase 3 is approved. Keep React calls behind the Spring /api boundary. Publish the source-only neighborhood graph in a single transaction. Use npm ci and npm run build in frontend, and run Playwright only against an isolated synthetic database as described in frontend/README.md. Preserve keyboard access, mobile layouts and reversible preferences.
