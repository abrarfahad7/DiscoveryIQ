do $$
begin
    if to_regclass('movie_vectors') is not null then
        create index if not exists semantic_hnsw on movie_vectors using hnsw(embedding vector_cosine_ops);
    end if;
end $$;
create index recently_popular on title_info(popularity desc nulls last,movie_id);
create index localized_popular on release_info(language,votes desc nulls last,movie_id);
