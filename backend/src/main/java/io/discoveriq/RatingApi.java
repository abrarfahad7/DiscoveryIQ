package io.discoveriq;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.time.Instant;
import java.util.List;
import static org.springframework.http.HttpStatus.NOT_FOUND;

@RestController
@RequestMapping("/api/users/{userId}/ratings")
class RatingApi {
    private final JdbcClient db;

    RatingApi(JdbcClient db) {
        this.db = db;
    }

    record Input(@NotNull @Min(1) @Max(5) Integer score) {}
    record Rating(int movieId, int score, Instant ratedAt) {}

    @PutMapping("/{movieId}")
    Rating rate(@PathVariable @Positive int userId, @PathVariable @Positive int movieId,
                @RequestBody @Valid Input input) {
        return db.sql("""
            insert into ratings(user_id, movie_id, score)
            select u.id, m.id, ? from users u cross join movies m
            where u.id=? and u.demo and m.id=?
            on conflict (user_id,movie_id) do update set score=excluded.score,
                rated_at=case when ratings.score=excluded.score then ratings.rated_at else now() end
            returning movie_id, score, rated_at
            """).params(input.score(), userId, movieId).query(Rating.class).optional()
            .orElseThrow(() -> new ResponseStatusException(NOT_FOUND, "Unknown demo user or movie"));
    }

    @GetMapping
    List<Rating> ratings(@PathVariable @Positive int userId,
                         @RequestParam(defaultValue="0") @PositiveOrZero int page,
                         @RequestParam(defaultValue="20") @Min(1) @Max(100) int size) {
        if (!db.sql("select exists(select from users where id=?)").param(userId).query(Boolean.class).single()) {
            throw new ResponseStatusException(NOT_FOUND, "Unknown user");
        }
        return db.sql("""
            select movie_id, score, rated_at from ratings where user_id=?
            order by movie_id limit ? offset ?
            """).params(userId, size, (long) page * size).query(Rating.class).list();
    }
}
