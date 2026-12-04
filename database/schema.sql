CREATE DATABASE IF NOT EXISTS business_listings
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE business_listings;

CREATE TABLE IF NOT EXISTS listing_master (
    id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
    business_name VARCHAR(255) NOT NULL,
    category      VARCHAR(100) NOT NULL,
    city          VARCHAR(100) NOT NULL,
    address       VARCHAR(500) NOT NULL,
    phone         VARCHAR(30)  DEFAULT NULL,
    source        VARCHAR(100) NOT NULL,
    -- SHA-256 of the normalised name, address and city. A unique index over the
    -- three text columns themselves would exceed MySQL's index length limit.
    dedupe_key    CHAR(64)     CHARACTER SET ascii NOT NULL,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_listing_dedupe_key (dedupe_key),
    KEY idx_listing_city (city),
    KEY idx_listing_category (category),
    KEY idx_listing_source (source),
    KEY idx_listing_business_name (business_name)
) ENGINE = InnoDB
  DEFAULT CHARSET = utf8mb4
  COLLATE = utf8mb4_unicode_ci;
