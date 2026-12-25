package io.discoveriq;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import java.util.Optional;
import java.util.List;

interface Movies extends Repository<Movie, Integer> {
    Optional<Movie> findById(Integer id);

    @Query(value = """
        select c.* from catalog c left join release_info f on f.movie_id=c.id
        left join title_info t on t.movie_id=c.id
        left join charts h on h.movie_id=c.id and h.shelf=:shelf
        where (:shelf='' or h.position is not null)
          and (:kind='' or c.kind=:kind) and (:score=0 or f.score>=:score)
          and (:status='' or t.status=:status) and (:service='' or :service=any(t.providers))
          and (:minutes=0 or t.runtime between 1 and :minutes)
          and (:episodes=0 or t.episode_count between 1 and :episodes)
          and (:language='' or f.language=:language)
          and (:country='' or :country=any(f.countries))
          and (:title='' or strpos(lower(title),lower(:title))>0
               or strpos(lower(t.original_title),lower(:title))>0 or strpos(lower(t.aliases),lower(:title))>0)
          and (:genre = '' or exists (
              select 1 from unnest(genres) g where lower(g) = lower(:genre)))
          and (:since is null or substring(title from '[(]([0-9]{4})[)]$') >= cast(:since as text))
        order by h.position, case when :sort='popular' then t.popularity end desc nulls last,
                 case when :sort='score' then f.score end desc nulls last, case when :sort='recent' then substring(title from '[(]([0-9]{4})[)]$') end desc nulls last,
                 case when :sort='alpha' then lower(title) end, id
        """, nativeQuery = true)
    Page<Movie> search(String title, String genre, Integer since, String sort,
                       String shelf, String language, String country, String kind, int score, String status,
                       String service, int minutes, int episodes, Pageable page);

    @Query(value = """
        select c.* from catalog c join (
            select movie_id, count(*) as votes from ratings group by movie_id
            order by votes desc, movie_id limit :limit
        ) r on r.movie_id=c.id order by votes desc, c.id
        """, nativeQuery = true)
    List<Movie> popular(int limit);
}
