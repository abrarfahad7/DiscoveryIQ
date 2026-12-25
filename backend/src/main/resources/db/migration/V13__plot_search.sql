create table title_keywords (
    movie_id integer primary key references movies on delete cascade,
    tags text[] not null,
    fetched timestamptz not null default now()
);

-- Match the expression in the lexical candidate query, without duplicating the summaries.
create index plot_words on release_info using gin
    (to_tsvector('english',coalesce(overview,'')));
