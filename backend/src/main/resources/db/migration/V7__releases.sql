alter table movie_identities drop constraint movie_identities_method_check;
alter table movie_identities add check (method in ('imdb','reviewed','tmdb'));
create index identity_lookup on movie_identities(tmdb_id);
create table release_info (
    movie_id int primary key references movies on delete cascade,
    language text, countries text[], score real, votes int, overview text,
    updated timestamptz not null default now()
);
create table charts (
    shelf text, position int, movie_id int references movies on delete cascade,
    primary key(shelf,movie_id)
);
