package io.discoveriq;

import jakarta.validation.constraints.Positive;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import static org.springframework.http.HttpStatus.NOT_FOUND;

@RestController
@RequestMapping("/api")
class MediaApi {
    private final Movies movies;
    private final TmdbClient client;

    private final JdbcClient db;
    MediaApi(Movies movies, TmdbClient client, JdbcClient db) {
        this.db = db;
        this.movies = movies;
        this.client = client;
    }

    @GetMapping("/tmdb/enabled")
    boolean enabled() {
        return client.enabled();
    }

    record Result(TmdbClient.Media tmdb, Double average, long votes, boolean unavailable) {}

    @GetMapping("/movies/{id}/media")
    Result media(@PathVariable @Positive int id, @RequestParam(defaultValue="false") boolean full) {
        var movie = movies.findById(id).orElseThrow(() -> new ResponseStatusException(NOT_FOUND));
        var stored = db.sql("""
            select i.tmdb_id,t.poster,t.backdrop,f.overview,f.score,f.votes,t.runtime
            from title_info t join release_info f using(movie_id) join movie_identities i using(movie_id)
            where movie_id=?
            """).param(id).query((rs,n)->new TmdbClient.Media(rs.getInt(1),
                TmdbClient.image(rs.getString(2),"w500"),TmdbClient.image(rs.getString(3),"w1280"),
                rs.getString(4),rs.getDouble(5),rs.getInt(6),rs.getInt(7),java.util.List.of(),
                null,java.util.List.of(),java.util.List.of())).optional();
        if (!client.enabled() || (!full && stored.isPresent())) return result(id, full, stored.orElse(null), false);
        var identity = db.sql("""
            select tmdb_id,imdb_id from movie_identities where movie_id=? and catalog_title=?
            """).params(id, movie.title).query(TmdbClient.Identity.class).optional();
        try {
            var media = identity.isPresent() ? client.byIdentity(identity.get(),movie.kind) : client.lookup(movie.title, full);
            return result(id, full, media.orElse(stored.orElse(null)), false);
        } catch (ResponseStatusException e) {
            if (e.getStatusCode().value() != 503) throw e;
            return result(id, full, stored.orElse(null), true);
        }
    }

    private Result result(int id, boolean full, TmdbClient.Media media, boolean unavailable) {
        if (!full) return new Result(media, null, 0, unavailable);
        return db.sql("""
            select avg(score)::double precision as average, count(*) as votes
            from ratings r join users u on u.id=r.user_id
            where movie_id=? and not u.demo
            """).param(id).query((rs, row) -> new Result(media,
                rs.getObject("average", Double.class), rs.getLong("votes"), unavailable)).single();
    }
}
