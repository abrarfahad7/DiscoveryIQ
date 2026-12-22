-- Keep movie-era primary keys and all feedback. TMDB movie and TV IDs overlap.
alter table movies add column kind text not null default 'movie' check(kind in ('movie','tv'));
alter table movie_identities add column kind text not null default 'movie';
alter table movies add unique(id,kind);
alter table movie_identities add foreign key(movie_id,kind) references movies(id,kind) on delete cascade;
create index provider_lookup on movie_identities(kind,tmdb_id);
create unique index provider_series on movie_identities(tmdb_id) where kind='tv';
create or replace view catalog as
select m.id,m.title,array(select genre from movie_genres where movie_id=m.id order by genre) as genres,m.kind
from movies m;
create table title_info (
  movie_id integer primary key references movies on delete cascade,
  original_title text, premiere date, poster text, backdrop text,
  popularity real, status text, runtime integer, episode_count integer, providers text[],
  aliases text, details_updated timestamptz
);
create index release_order on title_info(premiere desc, movie_id);
create index browse_language on release_info(language,movie_id);
create index browse_country on release_info using gin(countries);
create table sync_state (
  job text primary key, progress integer default 0, refreshed timestamptz default now()
);
create table episodes (
  series integer references movies on delete cascade,
  season integer check(season>=0), number integer check(number>0),
  title text not null, aired date, runtime integer, summary text,
  primary key(series,season,number)
);
create table episode_history (
  profile integer references profiles, series integer, season integer, number integer,
  watched timestamptz not null default now(), primary key(profile,series,season,number),
  foreign key(series,season,number) references episodes
);
