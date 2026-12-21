package io.discoveriq;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.UUID;

import static org.springframework.http.HttpStatus.NOT_FOUND;

@RestController
@RequestMapping("/api")
class ExperimentApi {
    static final String NAME = "hybrid-v1";
    private final JdbcClient db;

    ExperimentApi(JdbcClient db) {
        this.db = db;
    }

    // Explicit odd/even demo cohorts. This is not randomized production enrollment.
    static String variant(int userId) {
        return userId % 2 == 1
                ? "hybrid" : "collaborative";
    }

    record View(@NotNull UUID requestId, @Positive int movieId, @NotNull Boolean clicked) {}
    record Summary(String variant, long profiles, long views, long clicks, double ctr) {}

    @PutMapping("/users/{userId}/impressions")
    void record(@PathVariable @Positive int userId, @RequestBody @Valid View view) {
        int writes = db.sql("""
            insert into experiment_views(experiment,variant,user_id,request_id,movie_id,clicked)
            select ?,?,u.id,?,m.id,? from users u cross join movies m
            where u.demo and u.id=? and m.id=?
            on conflict(experiment,user_id,request_id,movie_id) do update
            set clicked=experiment_views.clicked or excluded.clicked
            """).params(NAME, variant(userId), view.requestId(), view.clicked(), userId, view.movieId()).update();
        if (writes == 0) throw new ResponseStatusException(NOT_FOUND, "Unknown demo profile or movie");
    }

    @GetMapping("/experiments/hybrid-v1")
    List<Summary> summary(@RequestParam(defaultValue="30") @Min(1) @Max(365) int days) {
        return db.sql("""
            select variant,count(distinct user_id) profiles,count(*) as views,
                   count(*) filter(where clicked) clicks,avg(clicked::int)::double precision ctr
            from experiment_views where experiment=? and seen_at>=now()-make_interval(days=>?)
            group by variant order by variant
            """).params(NAME, days).query(Summary.class).list();
    }

    record Pipeline(long pending, long delivered, long processed) {}

    @GetMapping("/analytics/delivery")
    Pipeline delivery() {
        return db.sql("""
            select count(*) filter(where sent_at is null) pending, count(sent_at) delivered,
                   (select count(*) from processed_events) processed from interaction_outbox
            """).query(Pipeline.class).single();
    }
}
