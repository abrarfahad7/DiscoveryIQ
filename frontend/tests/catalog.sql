-- Synthetic fixture for an empty, migrated CI database only.
begin;
insert into movies select n, 'Cinema ' || n || ' (1999)' from generate_series(1,30) n;
insert into genres values ('Comedy'), ('Drama');
insert into movie_genres select id, case when id=2 then 'Drama' else 'Comedy' end from movies;
insert into users(id) values (1),(2);
insert into ratings(user_id,movie_id,score) values (1,1,5),(1,3,4),(2,1,4),(2,2,2);
commit;
