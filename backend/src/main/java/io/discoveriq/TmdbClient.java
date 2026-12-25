package io.discoveriq;

import com.fasterxml.jackson.databind.JsonNode;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.server.ResponseStatusException;

import java.text.Normalizer;
import java.time.Duration;
import java.util.*;
import java.util.regex.Pattern;

import static org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE;

@Component
class TmdbClient {
    private static final Pattern MOVIE = Pattern.compile("^(.+?)\\s+\\((\\d{4})\\)\\s*$");
    private final Cache<String, Optional<Media>> cache = Caffeine.newBuilder()
            .maximumSize(8500).expireAfterWrite(Duration.ofHours(12)).build();
    private final RestClient client;
    private volatile long retryAfter;
    private long nextCall;

    @Autowired
    TmdbClient(@Value("${TMDB_READ_TOKEN:}") String token) {
        var transport = new SimpleClientHttpRequestFactory();
        transport.setConnectTimeout(2500);
        transport.setReadTimeout(5000);
        client = token.isBlank() ? null : RestClient.builder().baseUrl("https://api.themoviedb.org/3")
                .requestFactory(transport).defaultHeaders(h -> h.setBearerAuth(token.strip())).build();
    }

    TmdbClient(RestClient client) {
        this.client = client;
    }

    record Identity(int tmdbId, String imdbId) {}

    // A verified identity takes precedence over a title match, including a cached miss.
    Optional<Media> byIdentity(Identity identity) {
        return byIdentity(identity, "movie");
    }

    Optional<Media> byIdentity(Identity identity, String kind) {
        if (!enabled()) return Optional.empty();
        return cache.get(kind + ":identity:" + identity.tmdbId() + ":" + identity.imdbId(), key -> {
            var item = request("/" + kind + "/{id}?language=en-US&append_to_response=credits,videos,watch/providers,keywords", identity.tmdbId());
            if (item.path("id").asInt() != identity.tmdbId() || item.path("adult").asBoolean()) {
                return Optional.empty();
            }
            if (identity.imdbId() != null && !identity.imdbId().equals(item.path("imdb_id").asText())) {
                return Optional.empty();
            }
            return Optional.of(parse(item));
        });
    }

    record Actor(String name, String character) {}
    record Media(int tmdbId, String poster, String backdrop, String overview,
                 double rating, int votes, int runtime, List<Actor> cast, String trailer,
                 List<String> directors, List<Streaming> streaming, String status, int episodes, int seasons, List<String> keywords) {}
    record Streaming(String country, List<String> services) {}

    boolean enabled() { return client != null; }

    Optional<Media> lookup(String name, boolean full) {
        if (!enabled()) return Optional.empty();
        var match = cache.get("movie:" + name, key -> search(name));
        if (!full || match.isEmpty()) return match;
        int id = match.get().tmdbId();
        return byIdentity(new Identity(id, null));
    }

    private static String normalize(String title) {
        return Normalizer.normalize(title, Normalizer.Form.NFKD).toLowerCase(Locale.ROOT)
                .replaceAll("[^\\p{L}\\p{N}]", "");
    }

    private Optional<Media> search(String title) {
        var parts = MOVIE.matcher(title);
        if (!parts.matches()) return Optional.empty();
        var name = parts.group(1).replaceFirst("\\s+\\(.*$", "")
                .replaceFirst("^(.+), (The|An|A)$", "$2 $1");
        var year = parts.group(2);
        var data = request("/search/movie?query={q}&primary_release_year={y}&language=en-US&include_adult=false",
                name, year);
        if (data.path("total_pages").asInt() > 1) return Optional.empty();
        String expected = normalize(name);
        Media found = null;
        List<JsonNode> releases = new ArrayList<>();
        for (JsonNode item : data.path("results")) {
            if (item.path("adult").asBoolean() || item.path("id").asInt() <= 0 ||
                    !item.path("release_date").asText("").startsWith(year + "-")) continue;
            releases.add(item);
            if (!normalize(item.path("title").asText("")).equals(expected) &&
                    !normalize(item.path("original_title").asText("")).equals(expected)) continue;
            if (found != null) return Optional.empty();
            found = parse(item);
        }
        if (found == null && releases.size() == 1) {
            var release = releases.getFirst();
            var aliases = request("/movie/{id}/alternative_titles", release.path("id").asInt());
            for (var alias : aliases.path("titles")) {
                if (expected.equals(normalize(alias.path("title").asText("")))) {
                    return Optional.of(parse(release));
                }
            }
        }
        return Optional.ofNullable(found);
    }

    private synchronized void throttle() {
        if (System.currentTimeMillis() < retryAfter) throw unavailable();
        long delay = nextCall - System.currentTimeMillis();
        if (delay > 0) {
            try { Thread.sleep(delay); }
            catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw unavailable();
            }
        }
        nextCall = System.currentTimeMillis() + 125;
    }

    private ResponseStatusException unavailable() {
        return new ResponseStatusException(SERVICE_UNAVAILABLE, "TMDB temporarily unavailable");
    }

    JsonNode season(int id, int season) {
        return request("/tv/{id}/season/{season}?language=en-US",id,season).path("episodes");
    }

    private JsonNode request(String path, Object... args) {
        throttle();
        try {
            var result = client.get().uri(path, args).retrieve().body(JsonNode.class);
            if (result == null) throw unavailable();
            return result;
        } catch (RestClientException e) {
            if (e instanceof RestClientResponseException missing && missing.getStatusCode().value() == 404) {
                return com.fasterxml.jackson.databind.node.MissingNode.getInstance();
            }
            retryAfter = System.currentTimeMillis() +
                    (e instanceof RestClientResponseException r && r.getStatusCode().value() == 429 ? 60000 : 15000);
            throw unavailable();
        }
    }

    static Media parse(JsonNode item) {
        List<Actor> actors = new ArrayList<>();
        for (var actor : item.path("credits").path("cast")) {
            String name = actor.path("name").asText("");
            if (!name.isBlank()) actors.add(new Actor(name, actor.path("character").asText("")));
            if (actors.size() == 8) break;
        }
        String trailer = null;
        for (var video : item.path("videos").path("results")) {
            String key = video.path("key").asText("");
            if (!video.path("site").asText().equals("YouTube") ||
                    !video.path("type").asText().equals("Trailer") || !key.matches("[A-Za-z0-9_-]{11}")) continue;
            trailer = "https://www.youtube.com/watch?v=" + key;
            if (video.path("official").asBoolean()) break;
        }
        List<String> directors = new ArrayList<>();
        for (var person : item.path("credits").path("crew")) {
            if ("Director".equals(person.path("job").asText())) directors.add(person.path("name").asText());
        }
        List<Streaming> streaming = new ArrayList<>();
        var regions = item.path("watch/providers").path("results");
        regions.fieldNames().forEachRemaining(country -> {
            List<String> services = new ArrayList<>();
            for (var provider : regions.path(country).path("flatrate")) {
                services.add(provider.path("provider_name").asText());
            }
            if (!services.isEmpty() && country.matches("[A-Z]{2}")) {
                streaming.add(new Streaming(country, List.copyOf(services)));
            }
        });
        Set<String> keywords = new TreeSet<>();
        var metadata = item.path("keywords");
        for (var entry : metadata.path(metadata.has("keywords") ? "keywords" : "results")) {
            String name = entry.path("name").asText("").strip().toLowerCase(Locale.ROOT);
            if (!name.isBlank()) keywords.add(name);
        }
        return new Media(item.path("id").asInt(), image(item,"poster_path","w500"),
                image(item,"backdrop_path","w1280"), item.path("overview").asText(""),
                item.path("vote_average").asDouble(), item.path("vote_count").asInt(),
                item.path("runtime").asInt(item.path("episode_run_time").path(0).asInt()), List.copyOf(actors), trailer, List.copyOf(directors), List.copyOf(streaming),item.path("status").asText(""),item.path("number_of_episodes").asInt(),
                item.path("number_of_seasons").asInt(), List.copyOf(keywords));
    }

    static String image(String path, String size) {
        return path != null && path.matches("/[A-Za-z0-9_-]+\\.(jpg|png)") ? "https://image.tmdb.org/t/p/" + size + path : null;
    }

    private static String image(JsonNode movie, String field, String size) {
        var path = movie.path(field).asText("");
        return path.matches("/[A-Za-z0-9_-]+\\.(jpg|png)") ? "https://image.tmdb.org/t/p/" + size + path : null;
    }
}
