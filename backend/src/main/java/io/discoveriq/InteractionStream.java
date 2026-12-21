package io.discoveriq;

import org.apache.kafka.clients.admin.NewTopic;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.annotation.Transactional;

import java.util.concurrent.TimeUnit;

@Configuration
@EnableScheduling
@ConditionalOnProperty(name="discovery.events", havingValue="true")
class InteractionStream {
    static final String TOPIC = "discoveriq.interactions.v1";
    private final JdbcClient db;
    private final KafkaTemplate<String,String> kafka;

    InteractionStream(JdbcClient db, KafkaTemplate<String,String> kafka) {
        this.db = db;
        this.kafka = kafka;
    }

    @Bean
    NewTopic interactions() {
        return new NewTopic(TOPIC, 1, (short) 1);
    }

    record Pending(long id, int userId) {}

    @Scheduled(fixedDelay=500)
    @Transactional
    public void publish() {
        var batch = db.sql("""
            select id,user_id from interaction_outbox where sent_at is null
            order by id limit 50 for update skip locked
            """).query(Pending.class).list();
        for (var event : batch) {
            try {
                kafka.send(TOPIC, String.valueOf(event.userId()), String.valueOf(event.id()))
                        .get(12, TimeUnit.SECONDS);
            } catch (Exception e) {
                if (e instanceof InterruptedException) Thread.currentThread().interrupt();
                LoggerFactory.getLogger(getClass()).warn("Delivery deferred for event {}", event.id());
                break;
            }
            db.sql("update interaction_outbox set sent_at=now() where id=?").param(event.id()).update();
        }
    }

    @KafkaListener(topics=TOPIC, groupId="discoveriq-analytics-v1")
    public void process(String id) {
        db.sql("""
            insert into processed_events(event_id)
            select id from interaction_outbox where id=? on conflict do nothing
            """).param(Long.parseLong(id)).update();
    }
}
