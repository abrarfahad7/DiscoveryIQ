package io.discoveriq;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.Instant;
import java.util.List;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import static org.springframework.http.HttpStatus.NOT_FOUND;

@RestController
@RequestMapping("/api")
class LibraryApi {
    private final JdbcClient db;

    LibraryApi(JdbcClient db) { this.db = db; }

    record Profile(int id, String name) {}
    record Name(@NotBlank @Size(max=32) String name) {}
    record Item(int id, String title, List<String> genres, String label, Instant added) {}
    record Person(String role, String name) {}
    record Library(List<Item> items, List<Person> people) {}
    record Selection(@NotBlank @Size(max=60) String label, @NotNull Boolean selected) {}
    record Favorite(@Pattern(regexp="Actor|Director") @NotNull String role,
                    @NotBlank @Size(max=120) String name, @NotNull Boolean selected) {}

    @GetMapping("/profiles")
    List<Profile> profiles() {
        return db.sql("select * from profiles order by id").query(Profile.class).list();
    }

    @Transactional
    @PutMapping("/profiles")
    Profile create(@RequestBody @Valid Name body) {
        db.sql("lock profiles in share row exclusive mode").update();
        String name = body.name.strip();
        return db.sql("select * from profiles where name=?").param(name).query(Profile.class).optional()
            .orElseGet(() -> {
                int id = db.sql("insert into users(id,demo) values(nextval('profile_ids'),true) returning id")
                        .query(Integer.class).single();
                db.sql("insert into profiles values (?,?)").params(id, name).update();
                return new Profile(id, name);
            });
    }

    private void requireProfile(int id) {
        if (!db.sql("select exists(select from profiles where id=?)").param(id).query(Boolean.class).single()) {
            throw new ResponseStatusException(NOT_FOUND, "Unknown profile");
        }
    }

    @GetMapping("/users/{id}/library")
    Library library(@PathVariable @Positive int id) {
        requireProfile(id);
        var items = db.sql("""
            select c.*,label,added from collection_items join catalog c on c.id=movie_id
            where user_id=? order by added desc, label,movie_id
            """).param(id).query((rs,n) -> new Item(rs.getInt("id"), rs.getString("title"),
                List.of((String[])rs.getArray("genres").getArray()), rs.getString("label"),
                rs.getTimestamp("added").toInstant())).list();
        var people = db.sql("select role,name from favorites where user_id=? order by role,name")
                .param(id).query(Person.class).list();
        return new Library(items, people);
    }

    @PutMapping("/users/{id}/library/{movie}")
    @Transactional
    boolean collect(@PathVariable @Positive int id, @PathVariable @Positive int movie,
                    @RequestBody @Valid Selection body) {
        requireProfile(id);
        if (!db.sql("select exists(select from movies where id=?)").param(movie).query(Boolean.class).single()) {
            throw new ResponseStatusException(NOT_FOUND, "Unknown movie");
        }
        db.sql(body.selected ? "insert into collection_items(user_id,label,movie_id) values(?,?,?) on conflict do nothing"
                             : "delete from collection_items where user_id=? and label=? and movie_id=?")
                .params(id, body.label.strip(), movie).update();
        if (body.label.strip().equals("Watched")) {
            db.sql("update users set feedback_version=gen_random_uuid() where id=?").param(id).update();
        }
        return body.selected;
    }

    @PutMapping("/users/{id}/people")
    boolean favorite(@PathVariable @Positive int id, @RequestBody @Valid Favorite body) {
        requireProfile(id);
        db.sql(body.selected ? "insert into favorites values(?,?,?) on conflict do nothing"
                             : "delete from favorites where user_id=? and role=? and name=?")
                .params(id, body.role, body.name.strip()).update();
        return body.selected;
    }
}
