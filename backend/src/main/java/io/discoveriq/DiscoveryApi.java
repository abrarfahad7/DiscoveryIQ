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

    DiscoveryApi(JdbcClient db, FeedCache cache) {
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
        return cache.get("diq:feed:" + ExperimentApi.NAME + ":" + variant + ":" + revision + ":" + limit,
                () -> rank(userId, limit, variant.equals("hybrid")));
    }

    private List<Pick> rank(int userId, int limit, boolean hybrid) {
        // The fallback aggregate can start parallel workers even under a false UNION guard.
        String votes = db.sql("select exists(select from movie_stats)").query(Boolean.class).single()
                ? "select movie_id,votes from movie_stats"
                : "select movie_id,count(*) as votes from ratings group by movie_id";
        return picks(db.sql("""
            with history as (
                select movie_id, coalesce(dismissed,false) as hidden,
                       coalesce(liked,false) or coalesce(score >= 4,false) as positive
                from (select * from ratings where user_id=:uid) r
                full join (select * from preferences where user_id=:uid) p using(movie_id)
                where score is not null or liked or dismissed
            ), edges as (
                select n.candidate, n.weight from neighbors n join history h on n.seed=h.movie_id
                where h.positive and not h.hidden
                union all
                select n.candidate, n.weight*0.15 from content_neighbors n join history h on n.seed=h.movie_id
                where :hybrid and h.positive and not h.hidden
            ), scores as (
                select candidate, sum(weight::double precision) as relevance
                from edges group by candidate
            ), votes as (
                %s
            )
            select c.*, s.relevance is not null as personalized
            from catalog c left join scores s on s.candidate=c.id
            left join votes v on v.movie_id=c.id
            where not exists(select from history where movie_id=c.id)
            order by s.relevance desc nulls last, v.votes desc nulls last, c.id limit :limit
            """.formatted(votes)).param("uid", userId).param("hybrid", hybrid).param("limit", limit));
    }

    @GetMapping("/movies/{id}/similar")
    List<Pick> similar(@PathVariable @Positive int id,
                       @RequestParam(defaultValue="6") @Min(1) @Max(100) int limit) {
        if (!db.sql("select exists(select from movies where id=?)").param(id)
                .query(Boolean.class).single()) {
            throw new ResponseStatusException(NOT_FOUND, "Movie not found");
        }
        return picks(db.sql("""
            with matches as (
                select candidate, weight from neighbors where seed=:id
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
