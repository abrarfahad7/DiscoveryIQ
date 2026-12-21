create table movies (
    id integer primary key,
    title text not null check (title <> '')
);

create table genres (
    name text primary key check (name <> '')
);

create table movie_genres (
    movie_id integer references movies,
    genre text references genres,
    primary key (movie_id, genre)
);
create index genre_lookup on movie_genres (genre, movie_id);

create table users (
    id integer primary key,
    demo boolean not null default false
);
insert into users values (10001, true);

create table ratings (
    user_id integer references users,
    movie_id integer references movies,
    score smallint not null check (score between 1 and 5),
    rated_at timestamptz not null default now(),
    primary key (user_id, movie_id)
);
create index ratings_by_movie on ratings (movie_id);

create view catalog as
select m.id, m.title, array(select genre from movie_genres
    where movie_id=m.id order by genre) as genres
from movies m;
