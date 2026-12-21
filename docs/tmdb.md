# Optional TMDB enrichment

[Request a developer API Read Access Token](https://www.themoviedb.org/settings/api) for personal noncommercial use. Review the [API terms and attribution guidance](https://developer.themoviedb.org/docs/faq). Keep the long read token private. The shorter API key is a different credential.

On the prepared Windows installation, from the repository root:

```powershell
.\scripts\Local.ps1 ConfigureTMDB
```

Paste the read token at the hidden prompt. The script validates it against TMDB, saves an encrypted copy under the current Windows account at %LOCALAPPDATA%\DiscoverIQ\tmdb.dpapi and restarts the packaged web server. Refresh the browser. To disconnect, stop the launcher, remove that specific file, and restart. Revoke an exposed token in TMDB settings.

For a standard checkout, provide TMDB_READ_TOKEN in the Spring process environment using a secret manager or masked prompt. Never set a VITE_ variable or pass the token as a command-line argument. The project does not read secrets from Git. GET /api/tmdb/enabled returns only whether a credential is configured.

GET /api/movies/{id}/media resolves the local movie's title and year. MovieLens and TMDB identifiers are unrelated. The adapter normalizes leading articles and punctuation, requires a unique same-year title match and rejects ambiguous results. This can miss alternate titles, release dates or remakes. Use ?full=true for runtime, cast, trailer, overview and MovieLens averages. Preview and detail responses are cached separately in memory for up to 12 hours. Requests are paced and HTTP 429 pauses further requests. Missing matches or unavailable images use original artwork. Scores are displayed separately for TMDB (10), MovieLens (5, excluding demo profiles) and your personal rating (5).

The app stays on loopback. Enabling this feature makes outbound requests. Spring sends movie titles and years to TMDB and requests details by TMDB ID. The browser requests images from TMDB and the credited TMDB logo from Wikimedia Commons. Videos open on YouTube only after a click. Do not assume these providers cannot infer viewing interests. No profile identifier, personal rating or search prompt is included in TMDB API calls.

This product uses the TMDB API but is not endorsed or certified by TMDB. [TMDB logo by Travis Bell](https://commons.wikimedia.org/wiki/File:Tmdb.new.logo.svg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), unmodified.
