package io.discoveriq;

import org.junit.jupiter.api.Test;
import java.io.IOException;
import static org.junit.jupiter.api.Assertions.*;

class CatalogTest {
    @Test
    void rejectsUnverifiedArchive() {
        assertThrows(IOException.class, () -> MovieLensImport.verify(new byte[]{1, 2}));
    }

    @Test
    void detailDoesNotShareMutableEntityArray() {
        var movie = new Movie();
        movie.id = 10;
        movie.genres = new String[]{"Drama"};
        var dto = CatalogApi.Detail.from(movie);
        movie.genres[0] = "Comedy";
        assertEquals("Drama", dto.genres().getFirst());
    }
}
