package io.discoveriq;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.LocalDate;
import java.util.List;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import static org.springframework.http.HttpStatus.*;

@RestController
@RequestMapping("/api/users/{profile}/series")
class SeriesApi {
    record Episode(int number, String title, LocalDate aired, Integer runtime, String summary, boolean watched) {}
    record Change(@NotNull Boolean watched) {}
    record Resume(int id, String title, int season, int number, int completed, Integer total) {}

    private final JdbcClient db;
    private final TmdbClient tmdb;

    SeriesApi(JdbcClient db, TmdbClient tmdb) {
        this.db=db;
        this.tmdb=tmdb;
    }

    @GetMapping("/{id}/{season}")
    List<Episode> season(@PathVariable @Positive int profile, @PathVariable @Positive int id,
                         @PathVariable @Min(1) @Max(1000) int season) {
        int tid = db.sql("""
            select tmdb_id from movie_identities where kind='tv' and movie_id=?
            and exists(select from profiles where id=?)
            """).params(id,profile).query(Integer.class).optional()
            .orElseThrow(() -> new ResponseStatusException(NOT_FOUND,"Unknown series or profile"));
        String job = "season/"+id+"/"+season;
        boolean fresh = db.sql("""
            select exists(select from sync_state where job=? and refreshed>now()-interval '1 day')
            """).param(job).query(Boolean.class).single();
        if (!fresh && tmdb.enabled()) {
            try {
                var data = tmdb.season(tid,season);
                if (data.isArray() && !data.isEmpty()) {
                    db.sql("""
                        with stored as (
                            insert into episodes(series,season,number,title,aired,runtime,summary)
                            select ?,?,episode_number,coalesce(name,''),air_date,runtime,overview
                            from jsonb_to_recordset(cast(? as jsonb))
                            as e(episode_number int,name text,air_date date,runtime int,overview text)
                            where episode_number>0
                            on conflict(series,season,number) do update set title=excluded.title,
                                aired=excluded.aired,runtime=excluded.runtime,summary=excluded.summary
                        ) insert into sync_state(job) values(?)
                        on conflict(job) do update set refreshed=now()
                        """).params(id,season,data.toString(),job).update();
                }
            } catch (ResponseStatusException ex) {
                if (!db.sql("select exists(select from episodes where series=? and season=?)")
                        .params(id,season).query(Boolean.class).single()) throw ex;
            }
        }
        return db.sql("""
            select e.number,title,aired,runtime,summary,h.watched is not null as watched
            from episodes e left join episode_history h on h.profile=? and h.series=e.series
                and h.season=e.season and h.number=e.number
            where e.series=? and e.season=? order by e.number
            """).params(profile,id,season).query(Episode.class).list();
    }

    @PutMapping("/{id}/{season}/{number}")
    boolean mark(@PathVariable @Positive int profile, @PathVariable @Positive int id,
                 @PathVariable @Positive int season, @PathVariable @Positive int number,
                 @RequestBody @Valid Change change) {
        if (change.watched) {
            int rows=db.sql("""
                insert into episode_history(profile,series,season,number)
                select ?,series,season,number from episodes where series=? and season=? and number=?
                and exists(select from profiles where id=?)
                on conflict(profile,series,season,number) do update set watched=episode_history.watched
                """).params(profile,id,season,number,profile).update();
            if (rows==0) throw new ResponseStatusException(NOT_FOUND,"Unknown episode or profile");
        } else {
            db.sql("delete from episode_history where profile=? and series=? and season=? and number=?")
                .params(profile,id,season,number).update();
        }
        return change.watched;
    }

    @GetMapping
    List<Resume> resume(@PathVariable @Positive int profile) {
        return db.sql("""
            with progress as (
                select distinct on(series) series,season,number,watched,
                    cast(count(*) over(partition by series) as int) as completed
                from episode_history where profile=? order by series,watched desc,season desc,number desc
            )
            select m.id,m.title,p.season,p.number,p.completed,t.episode_count as total
            from progress p join movies m on p.series=m.id left join title_info t on t.movie_id=m.id
            order by p.watched desc limit 100
            """).param(profile).query(Resume.class).list();
    }
}
