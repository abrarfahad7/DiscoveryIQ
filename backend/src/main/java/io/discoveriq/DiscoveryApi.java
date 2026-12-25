package io.discoveriq;

import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

import static org.springframework.http.HttpStatus.NOT_FOUND;

@RestController
@RequestMapping("/api")
class DiscoveryApi {
    private final JdbcClient db;

    private final FeedCache cache;

    private final SemanticApi semantic;

    DiscoveryApi(JdbcClient db, FeedCache cache, SemanticApi semantic) {
        this.semantic = semantic;
        this.cache = cache;
        this.db = db;
    }

    record Pick(int id, String title, List<String> genres, boolean personalized) {}

    record Regions(List<String> language, List<String> country) {}

    @GetMapping("/regions")
    Regions regions() {
        return new Regions(db.sql("select distinct language from release_info where language is not null order by 1")
                .query(String.class).list(), db.sql("select distinct unnest(countries) from release_info order by 1")
                .query(String.class).list());
    }

    @GetMapping("/users/{uid}/taste")
    List<String> taste(@PathVariable @Positive int uid) {
        return db.sql("select genre from taste join users on id=user_id where demo and id=? order by genre")
                .param(uid).query(String.class).list();
    }

    @org.springframework.transaction.annotation.Transactional
    @PutMapping("/users/{uid}/taste")
    List<String> change(@PathVariable @Positive int uid, @RequestParam @Size(max=64) String genre,
                        @RequestParam boolean selected) {
        if (db.sql("""
              update users set feedback_version=gen_random_uuid()
              where demo and id=? and exists(select from genres where name=?)
              """).params(uid, genre).update()==0) {
            throw new ResponseStatusException(NOT_FOUND, "Unknown profile or genre");
        }
        db.sql(selected ? "insert into taste values(?,?) on conflict do nothing"
                        : "delete from taste where user_id=? and genre=?").params(uid, genre).update();
        return taste(uid);
    }

    @GetMapping("/genres")
    List<String> genres() {
        return db.sql("select name from genres order by name").query(String.class).list();
    }

    @GetMapping("/users/{userId}/recommendations")
    List<Pick> feed(@PathVariable @Positive int userId,
                    @RequestParam(defaultValue="20") @Min(1) @Max(100) int limit) {
        String revision = db.sql("""
            select concat(feedback_version, ':', version) from users cross join serving_revision
            where demo and id=?
            """).param(userId).query(String.class).optional()
            .orElseThrow(() -> new ResponseStatusException(NOT_FOUND, "Unknown demo user"));
        var variant = ExperimentApi.variant(userId);
        return cache.get("diq:feed:v2:" + ExperimentApi.NAME + ":" + variant + ":" + revision + ":" + limit,
                () -> rank(userId, limit, variant.equals("hybrid")));
    }

    private List<Pick> rank(int userId, int limit, boolean hybrid) {
        // The fallback aggregate can start parallel workers even under a false UNION guard.
        String votes = db.sql("select exists(select from movie_stats)").query(Boolean.class).single()
                ? "select movie_id,votes from movie_stats"
                : "select movie_id,count(*) as votes from ratings group by movie_id";
        return picks(db.sql("""
            with history as (
                select movie_id, coalesce(dismissed,false) as hidden, coalesce(score<=2,false) as low,
                       coalesce(liked,false) or coalesce(score >= 4,false) as positive
                from (select * from ratings where user_id=:uid) r
                full join (select * from preferences where user_id=:uid) p using(movie_id)
                where score is not null or liked or dismissed
            ), edges as (
                select n.candidate, n.weight * case when h.hidden or h.low then -0.4 else 1 end as weight
                from neighbors n join history h on n.seed=h.movie_id
                where h.positive or h.hidden or h.low
                union all
                select movie_id, 0.12 from taste join movie_genres using(genre) where user_id=:uid
                union all
                select n.candidate, n.weight*0.15 * case when h.hidden or h.low then -0.4 else 1 end from content_neighbors n join history h on n.seed=h.movie_id
                where (:hybrid or n.seed>=1000000000) and (h.positive or h.hidden or h.low)
                union all
                select p.movie_id,0.35 from favorites f join title_people p using(role,name)
                where f.user_id=:uid
                union all
                select regional.movie_id,0.06 from (
                    select distinct f.language from history h join release_info f using(movie_id)
                    where h.positive and not h.hidden and not h.low
                ) langs cross join lateral (
                    select movie_id from release_info where language=langs.language
                    order by votes desc nulls last,movie_id limit 100
                ) regional
            ), scores as (
                select candidate, sum(weight::double precision) as relevance
                from edges group by candidate
            ), votes as (
                %s
            ), recent as (
                select movie_id, 0.025::double precision as boost from title_info
                where popularity>0 order by popularity desc nulls last,movie_id limit 250
            ), pool as materialized (
                select m.id,coalesce(s.relevance,0)+coalesce(r.boost,0) as score,coalesce(v.votes,0) as votes,
                       coalesce(s.relevance>0,false) as personal
                from movies m left join scores s on s.candidate=m.id left join votes v on v.movie_id=m.id
                left join recent r on r.movie_id=m.id
                where not exists(select from history where movie_id=m.id)
                  and not exists(select from collection_items where user_id=:uid and label='Watched' and movie_id=m.id)
                order by score desc,votes desc,m.id limit 500
            ), ranked as (
            select c.*, p.score, p.votes,p.personal,
                   row_number() over(partition by c.genres[1] order by p.score desc,p.votes desc,c.id) as repetition
            from catalog c join pool p on p.id=c.id
            )
            select *, personal as personalized from ranked
            order by score - greatest(repetition-3,0)*0.03 desc, votes desc nulls last, id limit :limit
            """.formatted(votes)).param("uid", userId).param("hybrid", hybrid).param("limit", limit));
    }

    @GetMapping("/movies/{id}/similar")
    List<Pick> similar(@PathVariable @Positive int id,
                       @RequestParam(defaultValue="6") @Min(1) @Max(100) int limit) {
        if (!db.sql("select exists(select from movies where id=?)").param(id)
                .query(Boolean.class).single()) {
            throw new ResponseStatusException(NOT_FOUND, "Movie not found");
        }
        if (id>=1000000000) semantic.prepare(id);
        return picks(db.sql("""
            with matches as (
                select candidate, weight from neighbors where seed=:id
                union all select candidate,weight from content_neighbors where seed=:id and :id>=1000000000
            ), related as (
                select candidate, weight as relevance from matches
                union all
                select c.id, (select count(*) from unnest(c.genres) g where g=any(m.genres))
                       / sqrt(cardinality(c.genres)*cardinality(m.genres))
                from catalog c cross join catalog m
                where m.id=:id and c.id<>m.id and c.genres && m.genres
                    and not exists(select from matches)
            )
            select c.*, false as personalized from related r join catalog c on c.id=r.candidate
            left join movie_stats v on v.movie_id=c.id
            order by r.relevance desc, v.votes desc nulls last, c.id limit :limit
            """).param("id", id).param("limit", limit));
    }

    private List<Pick> picks(JdbcClient.StatementSpec query) {
        return query.query((rs, row) -> new Pick(rs.getInt("id"), rs.getString("title"),
                List.of((String[]) rs.getArray("genres").getArray()), rs.getBoolean("personalized"))).list();
    }
}
