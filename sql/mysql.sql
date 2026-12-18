CREATE TABLE IF NOT EXISTS urls (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, url TEXT NOT NULL, url_hash CHAR(64) NOT NULL UNIQUE,
 family VARCHAR(40) NOT NULL, source VARCHAR(80) NOT NULL, intended VARCHAR(24) NOT NULL DEFAULT 'review',
 first_seen VARCHAR(30) NOT NULL, last_seen VARCHAR(30) NOT NULL, last_scan VARCHAR(30),
 last_inspection VARCHAR(30), in_sitemap TINYINT NOT NULL DEFAULT 0,
 INDEX ix_scan(last_scan), INDEX ix_inspect(last_inspection), INDEX ix_family(family)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS runs (
 id VARCHAR(36) PRIMARY KEY, started VARCHAR(30) NOT NULL, ended VARCHAR(30), state VARCHAR(20) NOT NULL,
 discovered INT DEFAULT 0, attempted INT DEFAULT 0, fetched INT DEFAULT 0, note TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS scans (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, url_id BIGINT NOT NULL, run_id VARCHAR(36) NOT NULL,
 scanned VARCHAR(30) NOT NULL, http_status INT, final_url TEXT, title TEXT, canonical TEXT, robots TEXT,
 word_count INT, content_hash CHAR(64), simhash CHAR(16), h1_count INT, elapsed_ms INT,
 internal_links INT, removed TINYINT, content_sample TEXT, error TEXT, indexable TINYINT,
 UNIQUE KEY uq_scan(url_id,run_id), INDEX ix_scanurl(url_id,id),
 FOREIGN KEY(url_id) REFERENCES urls(id), FOREIGN KEY(run_id) REFERENCES runs(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS issues (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, url_id BIGINT NOT NULL, code VARCHAR(70) NOT NULL,
 severity VARCHAR(8) NOT NULL, evidence TEXT NOT NULL, action TEXT NOT NULL,
 first_seen VARCHAR(30) NOT NULL, last_seen VARCHAR(30) NOT NULL, state VARCHAR(16) NOT NULL,
 UNIQUE KEY uq_issue(url_id,code), INDEX ix_issue(state,severity), FOREIGN KEY(url_id) REFERENCES urls(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS inspections (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, url_id BIGINT NOT NULL, checked VARCHAR(30) NOT NULL,
 verdict VARCHAR(40), coverage TEXT, last_google_crawl VARCHAR(40), fetch_state VARCHAR(80), robots_state VARCHAR(80),
 google_canonical TEXT, declared_canonical TEXT, json_payload LONGTEXT, error TEXT,
 INDEX ix_inspections(url_id,id), FOREIGN KEY(url_id) REFERENCES urls(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS performance (
 url_id BIGINT NOT NULL, day DATE NOT NULL, clicks DOUBLE NOT NULL, impressions DOUBLE NOT NULL,
 ctr DOUBLE NOT NULL, position DOUBLE NOT NULL, PRIMARY KEY(url_id,day),
 FOREIGN KEY(url_id) REFERENCES urls(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS property_performance (
 day DATE PRIMARY KEY, clicks DOUBLE, impressions DOUBLE, ctr DOUBLE, position DOUBLE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS quota (
 quota_day DATE PRIMARY KEY, attempts INT NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS ingestion (
 day DATE PRIMARY KEY, state VARCHAR(30) NOT NULL, rows_read INT NOT NULL, checked VARCHAR(30) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
