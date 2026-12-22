create sequence profile_ids start 11000;
create table profiles (
  id int primary key references users,
  name text not null unique
);
insert into profiles values (10001,'Demo 1'),(10002,'Demo 2');
create table collection_items (
  user_id integer references profiles,
  label text not null,
  movie_id integer references movies,
  added timestamptz not null default now(),
  primary key(user_id,label,movie_id)
);
create table favorites (
  user_id integer references profiles,
  role text check(role in ('Actor','Director')),
  name text not null,
  primary key(user_id,role,name)
);
