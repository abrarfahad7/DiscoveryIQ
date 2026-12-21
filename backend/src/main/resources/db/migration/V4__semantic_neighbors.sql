create table content_neighbors (
    seed integer references movies,
    candidate integer references movies,
    weight real not null check (weight>0),
    primary key(seed,candidate),
    check(seed<>candidate)
);
create trigger content_version after insert on content_neighbors
for each statement execute function refresh_graph_version();

do $$
begin
    if exists(select from pg_available_extensions where name='vector') then
        create extension if not exists vector;
        create table movie_vectors (
            movie_id integer primary key references movies,
            embedding vector(384) not null
        );
    end if;
end $$;
