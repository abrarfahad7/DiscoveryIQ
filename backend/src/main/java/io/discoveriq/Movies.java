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
        select * from catalog
        where strpos(lower(title), lower(:title)) > 0
          and (:genre = '' or exists (
              select 1 from unnest(genres) g where lower(g) = lower(:genre)))
        order by id
        """, nativeQuery = true)
    Page<Movie> search(String title, String genre, Pageable page);

    @Query(value = """
        select c.* from catalog c join (
            select movie_id, count(*) as votes from ratings group by movie_id
            order by votes desc, movie_id limit :limit
        ) r on r.movie_id=c.id order by votes desc, c.id
        """, nativeQuery = true)
    List<Movie> popular(int limit);
}
