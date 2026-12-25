# Local contextual search

## Using the app

Open **Explore → Natural language**. Use the search bar for paged results or **Ask DiscoverIQ** to describe a setting and refine it. Try a description followed by “after 2010” or “above 7”. Ratings use the stored TMDB score out of ten. The top bar returns up to 120 results in pages. Ask returns up to 24 cards and shortcuts to the first three. Switch between **All titles**, **Movies** and **TV series** to run the same request on that format. Reset clears the conversation.

## Local setup

Run Spring once to apply Flyway through V13. Follow [global catalog setup](global.md) to populate the database. In recommendations, use the same database environment as Spring and run

```shell
python -m pip install -r semantic.txt
python -m discoveriq.embeddings
python -m uvicorn discoveriq.semantic:app --host 127.0.0.1 --port 8001 --no-access-log
```

The first pass can take several minutes or longer on a CPU. The SQLite cache is resumable. Set DISCOVER_CACHE to a private local folder. The v2 cache is separate from the old 32-token cache. The initially downloaded, digest-checked ONNX exports of [multilingual MiniLM](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/tree/2c4055b12046f11709e9df2c122e59ffbdc2f900) and the [MS MARCO MiniLM cross-encoder](https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2/tree/a09144355adeed5f58c8ed011d209bf8ee5a1fec) live under the ignored data directory. No cloud inference is used. The optional local Ollama model explains the first result.

With TMDB_READ_TOKEN set privately, run `python -m discoveriq.keywords --limit 500` to enrich another batch. Full detail views, scheduled refreshes and expanded metadata requests also bring in tags. The keyword importer prioritizes previously opened or refreshed titles and samples other languages. Coverage is partial. Only provider IDs are needed for keyword downloads. The contextual query does not go to TMDB. The separate **Title** mode can send missing title searches to TMDB if enabled.

## Ranking

1. Encode title, original name, genres and synopsis with a 128-token window. PostgreSQL also indexes the entire stored overview for English full-text search.
2. Apply format and any supported query constraints. Compare the query with local keyword embeddings. Up to two close themes expand its meaning. Related terms are suggestions and can be inaccurate.
3. Combine exact local vector scores with lexical overlap, matching tags and literal title matches. The vector scan preserves recall for narrow filters at the cost of linear work per uncached query.
4. For ASCII queries containing letters, the English cross-encoder reads the expanded request together with each of the top 48 candidate descriptions, up to 256 tokens per pair. Other scripts retain multilingual retrieval without this English pass. Results are cached in memory for pagination. The FAISS or pgvector HNSW graph serves related-title requests separately.
5. The encoder polls for new titles and keyword changes every 30 seconds. Restart after metadata-only plot edits. An expanded catalog, different tags or a model revision can change rank.

## Reproducing a search check

Use a title already present in the local catalog. From the repository root, run the following with the recommendations environment active. Replace the placeholders with your own query and local ID.

```shell
python performance/check_context.py "your description" LOCAL_TITLE_ID --top 10
```

The check uses only the loopback Spring server. It compares GET /api/semantic with PUT /api/assistant, checks the combined and format-specific results, and verifies that the opposite format excludes the title. A single query does not measure overall search quality.
