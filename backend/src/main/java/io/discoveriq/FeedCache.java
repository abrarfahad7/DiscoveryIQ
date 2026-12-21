package io.discoveriq;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.List;
import java.util.function.Supplier;

@Component
class FeedCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final boolean enabled;

    FeedCache(StringRedisTemplate redis, ObjectMapper mapper, @Value("${discovery.cache}") boolean enabled) {
        this.redis = redis;
        this.mapper = mapper;
        this.enabled = enabled;
    }

    List<DiscoveryApi.Pick> get(String key, Supplier<List<DiscoveryApi.Pick>> compute) {
        if (!enabled) return compute.get();
        try {
            var json = redis.opsForValue().get(key);
            if (json != null) return mapper.readValue(json, new TypeReference<List<DiscoveryApi.Pick>>() {});
        } catch (Exception e) {
            LoggerFactory.getLogger(getClass()).warn("Feed cache read failed: {}", e.getClass().getSimpleName());
            return compute.get();
        }
        var result = compute.get();
        try {
            redis.opsForValue().set(key, mapper.writeValueAsString(result), Duration.ofMinutes(3));
        } catch (Exception e) {
            LoggerFactory.getLogger(getClass()).warn("Feed cache write failed: {}", e.getClass().getSimpleName());
        }
        return result;
    }
}
