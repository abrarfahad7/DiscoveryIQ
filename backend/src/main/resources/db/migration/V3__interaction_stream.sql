alter table users add column feedback_version uuid not null default gen_random_uuid();
create table interaction_outbox (
    id bigint generated always as identity primary key,
    user_id integer references users not null,
    movie_id integer references movies not null,
    kind text not null,
    changes jsonb not null,
    occurred_at timestamptz not null default clock_timestamp(),
    sent_at timestamptz
);
create index pending_events on interaction_outbox(id) where sent_at is null;
create index actor_events on interaction_outbox(user_id,id desc);
create table processed_events (
    event_id bigint primary key references interaction_outbox,
    processed_at timestamptz not null default now()
);

create table serving_revision (singleton boolean primary key check(singleton), version uuid not null);
insert into serving_revision values(true,gen_random_uuid());

create function refresh_graph_version() returns trigger language plpgsql as $$
begin
    update serving_revision set version=gen_random_uuid();
    return null;
end $$;
create trigger graph_version after insert on movie_stats for each statement execute function refresh_graph_version();

-- Transition tables avoid a per-row lookup during bulk MovieLens imports.
create function record_feedback() returns trigger language plpgsql as $$
begin
    update users set feedback_version=gen_random_uuid()
    where demo and id in (select user_id from changed);
    insert into interaction_outbox(user_id,movie_id,kind,changes)
    select n.user_id,n.movie_id,tg_table_name,to_jsonb(n)-'user_id'-'movie_id'-'rated_at'
    from changed n join users u on n.user_id=u.id where u.demo;
    return null;
end $$;

create trigger new_rating after insert on ratings referencing new table as changed
for each statement execute function record_feedback();
create trigger change_rating after update on ratings referencing new table as changed
for each statement execute function record_feedback();
create trigger new_preference after insert on preferences referencing new table as changed
for each statement execute function record_feedback();
create trigger change_preference after update on preferences referencing new table as changed
for each statement execute function record_feedback();
