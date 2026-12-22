# Optional TMDB enrichment

[Request a developer API Read Access Token](https://www.themoviedb.org/settings/api) for personal noncommercial use. Review the [API terms and attribution guidance](https://developer.themoviedb.org/docs/faq). Keep the long read token private. The shorter API key is a different credential.

On the prepared Windows installation, from the repository root:

```powershell
.\scripts\Local.ps1 ConfigureTMDB
```

Paste the read token at the hidden prompt. The script validates it against TMDB, saves an encrypted copy under the current Windows account at %LOCALAPPDATA%\DiscoverIQ\tmdb.dpapi and restarts the packaged web server. Refresh the browser. To disconnect, stop the launcher, remove that specific file, and restart. Revoke an exposed token in TMDB settings.

For a standard checkout, provide TMDB_READ_TOKEN in the Spring process environment using a secret manager or masked prompt. Never set a VITE_ variable or pass the token as a command-line argument. The project does not read secrets from Git. GET /api/tmdb/enabled returns only whether a credential is configured.

GET /api/movies/{id}/media resolves the local movie's title and year. MovieLens and TMDB identifiers are unrelated. Verified local IDs take priority and are bound to the catalog title. Without a mapping, the adapter normalizes leading articles and punctuation and requires a unique same-year title match. A single same-year candidate may also match an exact TMDB alternative title. Ambiguous results are withheld. Use ?full=true for runtime, cast, trailer, overview and MovieLens averages. Preview and detail responses are cached separately in memory for up to 12 hours. Requests are paced and HTTP 429 pauses further requests. Missing matches or unavailable images use original artwork. Scores are displayed separately for TMDB (10), MovieLens (5, excluding demo profiles) and your personal rating (5).

The app stays on loopback. Enabling this feature makes outbound requests. Spring sends movie titles and years to TMDB and requests details by TMDB ID. The browser requests images from TMDB and the credited TMDB logo from Wikimedia Commons. Videos open on YouTube only after a click. Do not assume these providers cannot infer viewing interests. No profile identifier, personal rating or search prompt is included in TMDB API calls.

## Full catalog audit

The optional batch job reads the [GroupLens 32M links file](https://files.grouplens.org/datasets/movielens/ml-32m-README.html) from a checksum-pinned local archive. It never imports the newer ratings. Observe the GroupLens research terms and acknowledge Harper and Konstan (2015), [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872). Keep audit files, movie records and individual mappings private.

Run from recommendations after applying Flyway V6, with semantic.txt installed, the database environment set and TMDB_READ_TOKEN provided privately. Set AUDIT_DIR to a private folder (the prepared machine uses %LOCALAPPDATA%\\DiscoverIQ). The default is ignored data/audit.

1. Run `python -m discoveriq.audit`. The first run downloads the 32M archive and checks TMDB identities for the 1M movies. Allow several minutes. Retry to resume after network errors. To refresh fully, archive the previous identities.jsonl first.
2. Inspect identities.jsonl. The job verifies the linked movie against IMDb, tries a unique TMDB find-by-IMDb result for missing or outdated links, and withholds conflicting IDs, year gaps above three years and titles without shared words across the sources. Some identifiers were retired or reused. Check title, year, alternate names and genre before accepting a conflict.
3. Optionally supply reviewed.json in that folder. Key it by local movie ID as a string. Each reviewed object contains title (exact local title), tmdb (positive integer) and imdb (e.g. tt1234567). A null entry excludes it from the identity table. The application retains conservative title search where no ID is installed.
4. Run `python -m discoveriq.audit --install` to replace mappings in one transaction. Incomplete scans and unresolved provider errors block installation. The movie catalog, recommendation graph and personal interactions are unchanged. Restart the app or refresh the page to load updated metadata.

This product uses the TMDB API but is not endorsed or certified by TMDB. [TMDB logo by Travis Bell](https://commons.wikimedia.org/wiki/File:Tmdb.new.logo.svg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), unmodified.
