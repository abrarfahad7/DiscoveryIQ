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
    private final RestClient client;

    SemanticApi(@Value("${encoder.origin:http://127.0.0.1:8001}") String origin) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(700);
        factory.setReadTimeout(3000);
        client = RestClient.builder().baseUrl(origin).requestFactory(factory).build();
    }

    @GetMapping("/api/semantic")
    CatalogApi.Results semantic(@RequestParam @NotBlank @Size(max=200) String title,
                                @RequestParam(defaultValue="") @Size(max=64) String genre,
                                @RequestParam(defaultValue="0") @Min(0) @Max(1000000) int page,
                                @RequestParam(defaultValue="24") @Min(1) @Max(100) int size) {
        try {
            return client.get().uri("/search?title={q}&genre={g}&page={p}&size={s}",
                    title, genre, page, size).retrieve().body(CatalogApi.Results.class);
        } catch (RestClientException e) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Semantic search unavailable");
        }
    }
}
