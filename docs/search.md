# Local semantic search

Run the Spring application once to apply Flyway through V4, import movies and publish the collaborative graph. In recommendations with the same database environment, run `python -m pip install -r semantic.txt` then `python -m uvicorn discoveriq.semantic:app --port 8001 --no-access-log`. Choose Explore → Natural language in React. Spring forwards GET /api/semantic?title=...&genre=...&page=0&size=24 to the loopback FastAPI process. Check http://127.0.0.1:8001/health for the selected engine.

The first run downloads the pinned [Xenova MiniLM ONNX export](https://huggingface.co/Xenova/all-MiniLM-L6-v2/tree/751bff37182d3f1213fa05d7196b954e230abad9) with digest checks. The weights stay under ignored data/. Model inference is local. Restart the encoder after changing the catalog. Title and genre embeddings cannot reliably answer plot, cast or availability questions. Literal title matches precede cosine similarity. Results are bounded to 120 before paging. The encoder receives no user ID.

Compose uses pgvector on PostgreSQL 17. V4 creates vector(384) storage when available. Exact search is suitable for this small catalog and avoids approximate recall loss. A plain PostgreSQL installation uses normalized NumPy dot products in memory. If installing pgvector after V4, create the extension and movie_vectors table as defined in V4 through an administrative migration, then restart the encoder.

The encoder also refreshes 30 positive neighbors per movie. Ranking combines collaborative weight and 0.15 times content similarity per seed, an experimental coefficient. Title search and the stored graph remain available if inference stops. No real-world engagement lift is assumed.
