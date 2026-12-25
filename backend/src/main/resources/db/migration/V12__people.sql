create table title_people (
    movie_id integer references movies on delete cascade,
    role text check (role in ('Actor','Director')),
    name text not null, primary key(movie_id,role,name)
);
create index known_credits on title_people(role,name,movie_id);
create function update_favorite_version() returns trigger language plpgsql as $$
begin
  update users set feedback_version=gen_random_uuid() where id=coalesce(new.user_id,old.user_id);
  return null;
end $$;
create trigger favorite_version after insert or delete on favorites
for each row execute function update_favorite_version();
