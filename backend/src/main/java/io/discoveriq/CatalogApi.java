package io.discoveriq;

import jakarta.validation.constraints.*;
import org.springframework.data.domain.PageRequest;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.List;
import static org.springframework.http.HttpStatus.NOT_FOUND;

@RestController
@RequestMapping("/api/movies")
class CatalogApi {
    private final Movies movies;

    CatalogApi(Movies movies) {
        this.movies = movies;
    }

    record Detail(int id, String title, List<String> genres, String kind) {
        static Detail from(Movie movie) {
            return new Detail(movie.id, movie.title, List.of(movie.genres), movie.kind);
        }
    }

    record Results(List<Detail> items, int page, int size, long total) {}

    @GetMapping
    Results list(@RequestParam(defaultValue="0") @Min(0) @Max(1000000) int page,
                 @RequestParam(defaultValue="20") @Min(1) @Max(100) int size,
                 @RequestParam(defaultValue="") @Size(max=200) String title,
                 @RequestParam(defaultValue="") @Size(max=64) String genre,
                 @RequestParam(required=false) @Min(1870) @Max(2200) Integer since,
                 @RequestParam(defaultValue="id") @Pattern(regexp="id|recent|alpha") String sort,
                 @RequestParam(defaultValue="") @Pattern(regexp="|trending|popular|now|upcoming") String shelf,
                 @RequestParam(defaultValue="") @Pattern(regexp="|[a-z]{2}") String language,
                 @RequestParam(defaultValue="") @Pattern(regexp="|[A-Z]{2}") String country) {
        var result = movies.search(title.strip(), genre.strip(), since, sort, shelf, language, country, PageRequest.of(page, size));
        return new Results(result.map(Detail::from).getContent(), page, size, result.getTotalElements());
    }

    @GetMapping("/{id}")
    Detail get(@PathVariable @Positive int id) {
        return movies.findById(id).map(Detail::from)
                .orElseThrow(() -> new ResponseStatusException(NOT_FOUND, "Movie not found"));
    }

    @GetMapping("/popular")
    List<Detail> popular(@RequestParam(defaultValue="10") @Min(1) @Max(100) int limit) {
        return movies.popular(limit).stream().map(Detail::from).toList();
    }
}
