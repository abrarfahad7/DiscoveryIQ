package io.discoveriq;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class TmdbTest {
    private final RestClient.Builder builder = RestClient.builder().baseUrl("https://fixture.invalid");
    private final MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
    private final TmdbClient client = new TmdbClient(builder.build());
    private final String match = """
        {"id":9,"title":"The Test","release_date":"1999-10-01","poster_path":"/abc.jpg"}
        """;

    @Test
    void matchesReorderedTitleAndCachesSeparateDetail() {
        server.expect(requestTo("https://fixture.invalid/search/movie?query=The%20Test&primary_release_year=1999&language=en-US&include_adult=false"))
            .andRespond(withSuccess("{\"results\":[" + match + "]}", MediaType.APPLICATION_JSON));
        server.expect(requestTo("https://fixture.invalid/movie/9?language=en-US&append_to_response=credits,videos,watch/providers,keywords"))
            .andRespond(withSuccess("""
                {"id":9,"keywords":{"keywords":[{"name":"Space Travel"}]},"watch/providers":{"results":{"US":{"flatrate":[{"provider_name":"TestStream"}]}}},
                 "credits":{"crew":[{"job":"Director","name":"Director A"}],"cast":[{"name":"Actor","character":"Pilot"}]},
                 "videos":{"results":[{"site":"YouTube","type":"Trailer","key":"invalid/path"},
                 {"site":"YouTube","type":"Trailer","key":"abcdefghijk","official":true}]},
                 "vote_average":8.4,"vote_count":54,"overview":"A story","poster_path":"https://evil.invalid"}
                """,MediaType.APPLICATION_JSON));
        var preview = client.lookup("Test, The (1999)",false).orElseThrow();
        assertEquals("https://image.tmdb.org/t/p/w500/abc.jpg", preview.poster());
        var data = client.lookup("Test, The (1999)",true).orElseThrow();
        assertEquals("Director A",data.directors().getFirst());
        assertEquals("TestStream",data.streaming().getFirst().services().getFirst());
        assertEquals("space travel",data.keywords().getFirst());
        assertEquals("Pilot",data.cast().getFirst().character());
        assertEquals(8.4,data.rating());
        assertEquals("https://www.youtube.com/watch?v=abcdefghijk",data.trailer());
        assertNull(data.poster());
        assertEquals(data,client.lookup("Test, The (1999)",true).orElseThrow());
        server.verify();
    }

    @Test
    void refusesAmbiguousOrMismatchedReleases() {
        server.expect(anything()).andRespond(withSuccess("{\"results\":["+match+","+match+"]}",MediaType.APPLICATION_JSON));
        server.expect(anything()).andRespond(withSuccess("{\"results\":["+match+"]}",MediaType.APPLICATION_JSON));
        assertTrue(client.lookup("The Test (1999)",false).isEmpty());
        assertTrue(client.lookup("The Test (2001)",false).isEmpty());
        assertTrue(new TmdbClient("").lookup("The Test (1999)",true).isEmpty());
        server.verify();
    }

    @Test
    void verifiedIdentityBypassesMissingTitleAndRejectsStaleLinks() {
        server.expect(anything()).andRespond(withSuccess("{\"results\":[]}", MediaType.APPLICATION_JSON));
        server.expect(requestTo("https://fixture.invalid/movie/40?language=en-US&append_to_response=credits,videos,watch/providers,keywords"))
                .andRespond(withSuccess("""
                    {"id":40,"imdb_id":"tt1000","title":"Unrelated translated title"}
                    """, MediaType.APPLICATION_JSON));
        server.expect(anything()).andRespond(withSuccess("""
                    {"id":42,"imdb_id":"tt1234"}
                    """, MediaType.APPLICATION_JSON));
        assertTrue(client.lookup("Alternative (1998)", false).isEmpty());
        var match = new TmdbClient.Identity(40, "tt1000");
        assertEquals(40, client.byIdentity(match).orElseThrow().tmdbId());
        assertTrue(client.byIdentity(match).isPresent());
        assertTrue(client.byIdentity(new TmdbClient.Identity(42, "tt4321")).isEmpty());
        server.verify();
    }

    @Test
    void requiresAnExactProviderAliasForAnOtherwiseDifferentTitle() {
        for (int i = 0; i < 2; i++) {
            server.expect(anything()).andRespond(withSuccess("{\"results\":[" + match + "]}", MediaType.APPLICATION_JSON));
            server.expect(requestTo("https://fixture.invalid/movie/9/alternative_titles"))
                    .andRespond(withSuccess("""
                        {"titles":[{"title":"Episode IV: Some Subtitle"}]}
                        """, MediaType.APPLICATION_JSON));
        }
        assertEquals(9, client.lookup("Episode IV - Some Subtitle (1999)", false).orElseThrow().tmdbId());
        assertTrue(client.lookup("Episode IV - Another Subtitle (1999)", false).isEmpty());
        server.verify();
    }

    @Test
    void throttledProviderEntersCooldown() {
        server.expect(anything()).andRespond(withStatus(HttpStatus.TOO_MANY_REQUESTS));
        assertThrows(ResponseStatusException.class,()->client.lookup("The Test (1999)",false));
        assertThrows(ResponseStatusException.class,()->client.lookup("Another (1999)",false));
        server.verify();
    }
}
