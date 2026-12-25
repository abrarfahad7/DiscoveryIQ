package io.discoveriq;

import jakarta.validation.constraints.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

@RestController
class SemanticApi {
    private final RestClient chat;
    private final RestClient client;

    SemanticApi(@Value("${encoder.origin:http://127.0.0.1:8001}") String origin) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(700);
        factory.setReadTimeout(3000);
        var generation = new SimpleClientHttpRequestFactory();
        generation.setConnectTimeout(700);
        generation.setReadTimeout(30000);
        chat = RestClient.builder().baseUrl(origin).requestFactory(generation).build();
        client = RestClient.builder().baseUrl(origin).requestFactory(factory).build();
    }

    record Prompt(@NotBlank @Size(max=600) String text, @Pattern(regexp="|movie|tv") String kind) {
        Prompt { if (kind == null) kind = ""; }
    }
    record Match(int id, String title, java.util.List<String> genres, Double score, String kind) {}
    record Answer(String reply, java.util.List<Match> items, java.util.List<String> related) {}

    void prepare(int seed) {
        try {
            client.put().uri("/neighbors/{id}",seed).retrieve().toBodilessEntity();
        } catch (RestClientException ignored) {
            // Similar titles can still use the stored graph or genre overlap offline.
        }
    }

    @PutMapping("/api/expand")
    Integer expand(@RequestBody java.util.Map<String,Object> filters) {
        try {
            return chat.post().uri("/expand").body(filters).retrieve().body(Integer.class);
        } catch (RestClientException e) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Filter lookup unavailable");
        }
    }

    record Refresh(boolean running, boolean error) {}

    @GetMapping("/api/refresh")
    Refresh status() {
        try {
            return client.get().uri("/refresh").retrieve().body(Refresh.class);
        } catch (RestClientException e) {
            return new Refresh(false,true);
        }
    }

    @PutMapping("/api/refresh")
    Refresh refresh() {
        try {
            return client.put().uri("/refresh").retrieve().body(Refresh.class);
        } catch (RestClientException e) {
            return new Refresh(false,true);
        }
    }

    record Lookup(@NotBlank @Size(max=200) String text) {}

    @PutMapping("/api/lookup")
    CatalogApi.Detail[] lookup(@RequestBody @jakarta.validation.Valid Lookup lookup) {
        try {
            return chat.post().uri("/lookup").body(lookup).retrieve().body(CatalogApi.Detail[].class);
        } catch (RestClientException e) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Online lookup unavailable");
        }
    }

    @PutMapping("/api/assistant")
    Answer ask(@RequestBody @jakarta.validation.Valid Prompt prompt) {
        try {
            return chat.post().uri("/assistant").body(prompt).retrieve().body(Answer.class);
        } catch (RestClientException e) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Local assistant unavailable");
        }
    }

    @GetMapping("/api/semantic")
    CatalogApi.Results semantic(@RequestParam @NotBlank @Size(max=200) String title,
                                @RequestParam(defaultValue="") @Size(max=64) String genre,
                                @RequestParam(defaultValue="") @Pattern(regexp="|movie|tv") String kind,
                                @RequestParam(defaultValue="0") @Min(0) @Max(1000000) int page,
                                @RequestParam(defaultValue="24") @Min(1) @Max(100) int size) {
        try {
            return chat.get().uri("/search?title={q}&genre={g}&kind={k}&page={p}&size={s}",
                    title, genre, kind, page, size).retrieve().body(CatalogApi.Results.class);
        } catch (RestClientException e) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Semantic search unavailable");
        }
    }
}
