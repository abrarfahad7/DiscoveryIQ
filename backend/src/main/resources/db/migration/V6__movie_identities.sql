-- No third-party identifiers ship in Git. Import only verified local matches.
create table movie_identities (
    movie_id integer primary key references movies on delete cascade,
    catalog_title text not null,
    tmdb_id integer not null check (tmdb_id > 0),
    imdb_id text check (imdb_id ~ '^tt[0-9]+$'),
    method text not null check (method in ('imdb','reviewed')),
    verified_at timestamptz not null default now()
);
