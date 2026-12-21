# Local hosting

DiscoverIQ runs on a personal computer. There is no cloud deployment. Keep the unauthenticated UI and API bound to loopback. GitHub Actions runs disposable tests on synthetic data. No personal catalog, interaction rows or trained artifacts are published.

## Standard installation

Use the [root setup](../README.md). The Maven local-ui profile copies the Vite production bundle from frontend/dist into the JAR. Open http://127.0.0.1:8080 for both the UI and API. After a frontend change rebuild Vite before running Maven. The Python encoder on 127.0.0.1:8001 is required for live semantic queries. The stored neighbor graph works without it. A first install needs internet access for dependencies, MovieLens and MiniLM. Once downloaded, local ranking and search work offline.

For optional Docker services see [streaming](stream.md) and [monitoring](observability.md). To use pgvector, start a new Compose installation before V4. Plain PostgreSQL falls back to exact NumPy retrieval. Local-only mode does not require Kafka, Redis or the telemetry stack. With delivery disabled, feedback stays in the PostgreSQL outbox.

## Windows portable installation

The existing portable layout uses [Local.ps1](../scripts/Local.ps1). This is a launcher for a prepared machine. Use the standard installation for a new checkout. From the repository root in PowerShell:

```powershell
.\scripts\Local.ps1
.\scripts\Local.ps1 Status
# To stop only this local installation, including its dedicated database
.\scripts\Local.ps1 Stop
```

Open http://127.0.0.1:5173. The packaged Spring process serves React and /api on that same port. Allow time for the encoder to refresh the local index. The launcher does not install a background service or start automatically on sign-in.

The prepared installation expects a sibling .tools folder containing pgsql/bin, jdk21.0.13_1/bin and a Python 3.12 environment at py/Scripts/python.exe with semantic.txt installed. Its private %LOCALAPPDATA%\DiscoverIQ folder contains app.jar, pgdata, pgpass-local and process logs. PostgreSQL 17 uses port 55439 and the discover role. Keep the password file and data folder private. Do not point Stop at a shared cluster.

To update the portable installation after a verified build, stop it and copy backend/target/discoveriq-0.1.0.jar to %LOCALAPPDATA%\DiscoverIQ\app.jar, then start again. Keep regular private PostgreSQL backups. A code checkout cannot recover personal ratings. Never use volume deletion to fix a migration failure.
