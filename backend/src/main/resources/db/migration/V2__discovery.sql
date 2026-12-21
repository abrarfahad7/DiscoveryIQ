create table preferences (
    user_id integer references users,
    movie_id integer references movies,
    liked boolean not null default false,
    saved boolean not null default false,
    dismissed boolean not null default false,
    primary key (user_id, movie_id)
);

-- Only the offline publisher writes these source-only model tables.
create table movie_stats (
    movie_id integer primary key references movies,
    votes integer not null check (votes >= 0)
);
create table neighbors (
    seed integer references movies,
    candidate integer references movies,
    weight real not null check (weight > 0 and weight <= 1),
    primary key (seed, candidate),
    check (seed <> candidate)
);
