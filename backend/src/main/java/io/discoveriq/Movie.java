package io.discoveriq;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
@Table(name = "catalog")
class Movie {
    @Id Integer id;
    String title;
    String kind;
    String[] genres;
}
