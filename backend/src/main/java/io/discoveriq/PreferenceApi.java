package io.discoveriq;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

import static org.springframework.http.HttpStatus.NOT_FOUND;

@RestController
@RequestMapping("/api/users/{userId}/preferences")
class PreferenceApi {
    private final JdbcClient db;

    PreferenceApi(JdbcClient db) {
        this.db = db;
    }

    record Change(@NotNull Boolean liked, @NotNull Boolean saved, @NotNull Boolean dismissed) {}
    record Entry(int movieId, String title, List<String> genres, boolean liked, boolean saved,
                 boolean dismissed, Integer score) {}

    @PutMapping("/{movieId}")
    Change replace(@PathVariable @Positive int userId, @PathVariable @Positive int movieId,
                   @RequestBody @Valid Change change) {
        int written = db.sql("""
            insert into preferences(user_id,movie_id,liked,saved,dismissed)
            select u.id,m.id,?,?,? from users u cross join movies m where u.id=? and u.demo and m.id=?
            on conflict(user_id,movie_id) do update set liked=excluded.liked,
                saved=excluded.saved, dismissed=excluded.dismissed
            """).params(change.liked(), change.saved(), change.dismissed(), userId, movieId).update();
        if (written == 0) throw new ResponseStatusException(NOT_FOUND, "Unknown demo user or movie");
        return change;
    }

    @GetMapping
    List<Entry> library(@PathVariable @Positive int userId,
                        @RequestParam(defaultValue="0") @PositiveOrZero int page) {
        if (!db.sql("select exists(select from users where demo and id=?)")
                .param(userId).query(Boolean.class).single()) {
            throw new ResponseStatusException(NOT_FOUND, "Unknown demo user");
        }
        return db.sql("""
            select c.*, p.liked, p.saved, p.dismissed, r.score
            from catalog c
            left join preferences p on p.movie_id=c.id and p.user_id=?
            left join ratings r on r.movie_id=c.id and r.user_id=?
            where p.saved or p.liked or p.dismissed or r.score is not null
            order by c.id limit 100 offset ?
            """).params(userId, userId, page * 100L).query((rs, row) ->
                new Entry(rs.getInt("id"), rs.getString("title"),
                        List.of((String[]) rs.getArray("genres").getArray()),
                        rs.getBoolean("liked"), rs.getBoolean("saved"), rs.getBoolean("dismissed"),
                        rs.getObject("score", Integer.class))).list();
    }
}
