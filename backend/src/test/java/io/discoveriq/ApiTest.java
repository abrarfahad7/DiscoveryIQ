package io.discoveriq;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties="spring.datasource.url=jdbc:postgresql://localhost:${DB_PORT:5432}/discoveriq_test")
@AutoConfigureMockMvc
@Transactional
@Sql(statements={
    "insert into movies values (1,'Red Sky'), (2,'Blue Sky'), (3,'Blue Sea')",
    "insert into genres values ('Drama'), ('Action')",
    "insert into movie_genres values (1,'Drama'), (2,'Action'), (3,'Drama')",
    "insert into users(id) values (1),(2)",
    "insert into ratings(user_id,movie_id,score) values (1,1,5),(1,2,3),(2,2,3)"
})
class ApiTest {
    @Autowired MockMvc api;

    @Test
    void onboardingIsPrivateAndReversible() throws Exception {
        String taste = "/api/users/10001/taste?genre=Drama&selected=";
        api.perform(put(taste+"true")).andExpect(jsonPath("$[0]").value("Drama"));
        api.perform(get("/api/users/10001/recommendations")).andExpect(jsonPath("$[0].id").value(1));
        api.perform(get("/api/users/10002/taste")).andExpect(jsonPath("$.length()").value(0));
        api.perform(put(taste+"false")).andExpect(jsonPath("$.length()").value(0));
        api.perform(put(taste.replace("10001","1")+"true")).andExpect(status().isNotFound());
    }

    @Test
    void watchedItemsArePrivateAndExcluded() throws Exception {
        var item = "/api/users/10001/library/2";
        for (int i=0; i<2; i++) {
            api.perform(put(item).contentType("application/json").content("""
                {"label":"Watched","selected":true}
                """)).andExpect(status().isOk());
        }
        api.perform(get("/api/users/10001/library")).andExpect(jsonPath("$.items.length()").value(1));
        api.perform(get("/api/users/10002/library")).andExpect(jsonPath("$.items.length()").value(0));
        api.perform(get("/api/users/10001/recommendations")).andExpect(jsonPath("$[0].id").value(1));
        api.perform(put(item).contentType("application/json").content("{}")).andExpect(status().isBadRequest());
        api.perform(put("/api/profiles").contentType("application/json").content("{\"name\":\"Sky\"}"))
            .andExpect(jsonPath("$.name").value("Sky"));
    }

    @Test
    void overlappingProviderIdsAreDistinct() throws Exception {
        db.update("insert into movies values(1500000001,'Example (2025)','tv')");
        db.update("""
            insert into movie_identities(movie_id,catalog_title,tmdb_id,method,kind)
            values(1,'Red Sky',1,'tmdb','movie'),(1500000001,'Example (2025)',1,'tmdb','tv')
            """);
        api.perform(get("/api/movies/1500000001")).andExpect(jsonPath("$.kind").value("tv"));
        api.perform(get("/api/movies/1")).andExpect(jsonPath("$.kind").value("movie"));
    }

    @Test
    void internationalFilters() throws Exception {
        db.update("insert into movies values(1500000001,'Example (2025)','tv')");
        db.update("""
            insert into title_info(movie_id,original_title,runtime,episode_count,status,providers)
            values (1500000001,'달',50,12,'Ended',array['Netflix'])
            """);
        api.perform(get("/api/movies?kind=tv&minutes=60&episodes=15&service=Netflix&status=Ended&title=달"))
            .andExpect(jsonPath("$.total").value(1));
        api.perform(get("/api/movies?kind=tv&episodes=8")).andExpect(jsonPath("$.total").value(0));
        api.perform(get("/api/movies?score=11")).andExpect(status().isBadRequest());
    }

    @Test
    void episodeProgressIsReversibleAndPerProfile() throws Exception {
        db.update("insert into movies values(1500000001,'Example (2025)','tv')");
        db.update("insert into movie_identities(movie_id,catalog_title,tmdb_id,method,kind) values(1500000001,'Example',1,'tmdb','tv')");
        db.update("insert into episodes(series,season,number,title) values(1500000001,1,1,'Pilot')");
        String list="/api/users/10001/series";
        String path=list+"/1500000001/1";
        api.perform(put(path+"/1").contentType("application/json").content("{\"watched\":true}"))
            .andExpect(status().isOk());
        api.perform(get(path)).andExpect(jsonPath("$[0].watched").value(true));
        api.perform(get(list)).andExpect(jsonPath("$[0].completed").value(1));
        api.perform(get("/api/users/10002/series")).andExpect(jsonPath("$.length()").value(0));
        api.perform(put(path+"/1").contentType("application/json").content("{\"watched\":false}"))
            .andExpect(status().isOk());
        api.perform(get(list)).andExpect(jsonPath("$.length()").value(0));
        api.perform(get(path+"/0")).andExpect(status().is4xxClientError());
    }

    @Test
    void favoriteDirectorsInfluenceFeed() throws Exception {
        db.update("insert into title_people values (3,'Director','Example')");
        db.update("insert into favorites values (10001,'Director','Example')");
        api.perform(get("/api/users/10001/recommendations")).andExpect(jsonPath("$[0].id").value(3));
        db.update("delete from favorites where user_id=10001");
        api.perform(get("/api/users/10001/recommendations")).andExpect(jsonPath("$[0].id").value(2));
    }

    @Test
    void rejectInvalidSemanticFormatBeforeContactingEncoder() throws Exception {
        api.perform(get("/api/semantic?title=Example&kind=unknown")).andExpect(status().isBadRequest());
        api.perform(put("/api/assistant").contentType("application/json").content("""
            {"text":"example","kind":"unsupported"}
            """)).andExpect(status().isBadRequest());
    }

    @Test
    void chartFilters() throws Exception {
        db.update("insert into release_info(movie_id,language,countries) values (2,'en',array['US'])");
        db.update("insert into charts values ('popular',1,2)");
        api.perform(get("/api/movies?shelf=popular&country=US&language=en")).andExpect(jsonPath("$.total").value(1));
        api.perform(get("/api/movies?shelf=popular&country=CA")).andExpect(jsonPath("$.total").value(0));
        api.perform(get("/api/movies?country=x")).andExpect(status().isBadRequest());
    }

    @Test
    void browseByYear() throws Exception {
        db.update("insert into movies values (4,'Night (2022)'),(5,'Day (2023)')");
        api.perform(get("/api/movies?since=2020&sort=recent&size=1"))
            .andExpect(jsonPath("$.items[0].id").value(5)).andExpect(jsonPath("$.total").value(2));
        api.perform(get("/api/movies?sort=no")).andExpect(status().isBadRequest());
    }

    @Test
    void deduplicatesDelayedImpressionsAndKeepsClick() throws Exception {
        for (boolean clicked : new boolean[]{false, true, false}) {
            api.perform(put("/api/users/10001/impressions").contentType("application/json")
                .content("""
                    {"requestId":"52ba5403-7399-41dd-937d-e4b4c5498443","movieId":1,"clicked":%s}
                    """.formatted(clicked))).andExpect(status().isOk());
        }
        api.perform(get("/api/experiments/hybrid-v1")).andExpect(jsonPath("$[0].views").value(1))
            .andExpect(jsonPath("$[0].clicks").value(1)).andExpect(jsonPath("$[0].ctr").value(1.0));
        api.perform(get("/api/experiments/hybrid-v1?days=0")).andExpect(status().isBadRequest());
    }

    @Test
    void onlyHybridUsesContentEdges() throws Exception {
        db.update("insert into content_neighbors values (1,3,0.8)");
        db.update("insert into preferences(user_id,movie_id,liked) values (10001,1,true),(10002,1,true)");
        api.perform(get("/api/users/10001/recommendations")).andExpect(jsonPath("$[0].id").value(3));
        api.perform(get("/api/users/10002/recommendations")).andExpect(jsonPath("$[0].id").value(2));
        api.perform(get("/api/analytics/delivery")).andExpect(jsonPath("$.pending").value(2));
    }

    private void preference(int id, boolean like, boolean save, boolean hide) throws Exception {
        api.perform(put("/api/users/10001/preferences/" + id).contentType("application/json")
                .content("{\"liked\":" + like + ",\"saved\":" + save + ",\"dismissed\":" + hide + "}"))
            .andExpect(status().isOk());
    }

    @Test
    void popularityAndGenreFallbackWithoutModel() throws Exception {
        api.perform(get("/api/users/10001/recommendations")).andExpect(jsonPath("$[0].id").value(2))
            .andExpect(jsonPath("$[0].personalized").value(false));
        api.perform(get("/api/movies/1/similar")).andExpect(jsonPath("$[0].id").value(3));
        api.perform(get("/api/genres")).andExpect(jsonPath("$[0]").value("Action"));
    }

    @Autowired org.springframework.jdbc.core.JdbcTemplate db;

    @Test
    void feedbackUpdatesRankingAndRestoresDismissals() throws Exception {
        db.update("insert into movie_stats values (1,1),(2,2),(3,0)");
        db.update("insert into neighbors values (1,3,0.8)");
        String feed = "/api/users/10001/recommendations";
        preference(1, false, true, false);
        api.perform(get(feed)).andExpect(jsonPath("$[0].id").value(2));
        preference(1, true, true, false);
        api.perform(get(feed)).andExpect(jsonPath("$[0].id").value(3))
            .andExpect(jsonPath("$[0].personalized").value(true)).andExpect(jsonPath("$.length()").value(2));
        api.perform(get("/api/movies/1/similar")).andExpect(jsonPath("$[0].id").value(3));
        preference(3, false, false, true);
        api.perform(get(feed)).andExpect(jsonPath("$.length()").value(1));
        preference(3, false, false, false);
        preference(1, false, true, false);
        api.perform(put("/api/users/10001/ratings/1").contentType("application/json")
            .content("{\"score\":5}")).andExpect(status().isOk());
        api.perform(get(feed)).andExpect(jsonPath("$[0].id").value(3));
        api.perform(get("/api/users/10001/preferences")).andExpect(jsonPath("$[0].saved").value(true))
            .andExpect(jsonPath("$[0].score").value(5)).andExpect(jsonPath("$.length()").value(1));
    }

    @Test
    void rejectsMissingFieldsImportedUsersAndInvalidLimits() throws Exception {
        api.perform(put("/api/users/10001/preferences/1").contentType("application/json")
            .content("{}")).andExpect(status().isBadRequest());
        api.perform(put("/api/users/1/preferences/1").contentType("application/json")
            .content("{\"liked\":true,\"saved\":false,\"dismissed\":false}")).andExpect(status().isNotFound());
        api.perform(get("/api/users/10001/recommendations?limit=0")).andExpect(status().isBadRequest());
    }

    @Test
    void combinesFiltersAndPaginates() throws Exception {
        api.perform(get("/api/movies?title=BLUE&genre=drama"))
            .andExpect(status().isOk()).andExpect(jsonPath("$.items[0].id").value(3))
            .andExpect(jsonPath("$.total").value(1));
        api.perform(get("/api/movies?size=1&page=1"))
            .andExpect(jsonPath("$.items[0].id").value(2)).andExpect(jsonPath("$.total").value(3));
    }

    @Test
    void returnsDetailsAndRanksByCount() throws Exception {
        api.perform(get("/api/movies/1")).andExpect(jsonPath("$.genres[0]").value("Drama"));
        api.perform(get("/api/movies/popular?limit=1"))
            .andExpect(jsonPath("$.length()").value(1)).andExpect(jsonPath("$[0].id").value(2));
    }

    @Test
    void replacesDemoScore() throws Exception {
        for (int score : new int[]{2, 5, 5}) {
            api.perform(put("/api/users/10001/ratings/1").contentType("application/json")
                .content("{\"score\":" + score + "}")).andExpect(status().isOk());
        }
        api.perform(get("/api/users/10001/ratings"))
            .andExpect(jsonPath("$.length()").value(1)).andExpect(jsonPath("$[0].score").value(5));
    }

    @Test
    void protectsImportedRatings() throws Exception {
        api.perform(put("/api/users/1/ratings/1").contentType("application/json")
                .content("{\"score\":2}")).andExpect(status().isNotFound());
    }

    @Test
    void reportsValidationAndMissingResources() throws Exception {
        api.perform(get("/api/movies/99")).andExpect(status().isNotFound())
            .andExpect(jsonPath("$.status").value(404));
        api.perform(get("/api/movies?size=101")).andExpect(status().isBadRequest());
        api.perform(put("/api/users/10001/ratings/1").contentType("application/json")
            .content("{\"score\":6}")).andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.status").value(400));
    }
}
