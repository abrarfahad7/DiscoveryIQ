create table taste (
  user_id integer references users,
  genre text references genres,
  primary key(user_id,genre)
);
