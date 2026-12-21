insert into users(id,demo) values (10002,true);

create table experiment_views (
    experiment text not null,
    variant text not null check (variant in ('hybrid','collaborative')),
    user_id integer references users not null,
    request_id uuid not null,
    movie_id integer references movies not null,
    clicked boolean not null,
    seen_at timestamptz not null default now(),
    primary key(experiment,user_id,request_id,movie_id)
);
create index experiment_window on experiment_views(experiment,seen_at);
