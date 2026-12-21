package io.discoveriq;

import org.postgresql.PGConnection;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.io.*;
import java.net.URI;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.zip.ZipFile;
import static java.nio.charset.StandardCharsets.ISO_8859_1;

@Component
@ConditionalOnProperty(name="movielens.enabled", havingValue="true")
class MovieLensImport implements ApplicationRunner {
    private static final Logger log = LoggerFactory.getLogger(MovieLensImport.class);
    private static final String URL = "https://files.grouplens.org/datasets/movielens/ml-1m.zip";
    private static final String SHA256 = "a6898adb50b9ca05aa231689da44c217cb524e7ebd39d264c56e2832f2c54e20";
    private final JdbcTemplate db;
    private final Path archive;

    MovieLensImport(JdbcTemplate db, @Value("${movielens.archive:data/ml-1m.zip}") Path archive) {
        this.db = db;
        this.archive = archive;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void run(ApplicationArguments args) throws Exception {
        if (Files.notExists(archive)) {
            log.info("Downloading MovieLens 1M from GroupLens");
            var connection = URI.create(URL).toURL().openConnection();
            connection.setConnectTimeout(15000);
            connection.setReadTimeout(60000);
            try (var stream = connection.getInputStream()) {
                byte[] bytes = stream.readNBytes(8_000_000);
                verify(bytes);
                Files.createDirectories(archive.toAbsolutePath().getParent());
                Files.write(archive, bytes, StandardOpenOption.CREATE_NEW);
            }
        }
        verify(Files.readAllBytes(archive));
        db.execute("select pg_advisory_xact_lock(60403883)");
        try (var zip = new ZipFile(archive.toFile())) {
            stage(zip, "movies", 3883);
            stage(zip, "users", 6040);
            stage(zip, "ratings", 1000209);
        }
        db.execute("""
            create temporary table parsed on commit drop as
            select split_part(line,'::',1)::int id, split_part(line,'::',2) title,
                   string_to_array(split_part(line,'::',3),'|') genres from raw_movies
            """);
        db.update("insert into movies select id,title from parsed on conflict do nothing");
        db.update("insert into genres select distinct unnest(genres) from parsed on conflict do nothing");
        db.update("insert into movie_genres select id,unnest(genres) from parsed on conflict do nothing");
        db.update("insert into users(id) select split_part(line,'::',1)::int from raw_users on conflict do nothing");
        int added = db.update("""
            insert into ratings select split_part(line,'::',1)::int, split_part(line,'::',2)::int,
                split_part(line,'::',3)::smallint, to_timestamp(split_part(line,'::',4)::bigint)
            from raw_ratings on conflict do nothing
            """);
        log.info("Inserted {} new MovieLens ratings", added);
    }

    static void verify(byte[] bytes) throws Exception {
        var hash = MessageDigest.getInstance("SHA-256").digest(bytes);
        if (!SHA256.equals(HexFormat.of().formatHex(hash))) {
            throw new IOException("MovieLens archive checksum mismatch");
        }
    }

    // Table names are internal constants. Load whole lines so quotes in titles stay literal.
    private void stage(ZipFile zip, String table, long expected) {
        db.execute("create temporary table raw_" + table + "(line text) on commit drop");
        db.execute((ConnectionCallback<Void>) connection -> {
            var copy = connection.unwrap(PGConnection.class).getCopyAPI();
            try (var reader = new InputStreamReader(zip.getInputStream(
                    zip.getEntry("ml-1m/" + table + ".dat")), ISO_8859_1)) {
                long count = copy.copyIn("copy raw_" + table +
                        " from stdin (format csv, delimiter E'\\t', quote E'\\x01')", reader);
                if (count != expected) throw new IOException("Unexpected row count for " + table);
                log.info("Staged {} {}", count, table);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
            return null;
        });
    }
}
