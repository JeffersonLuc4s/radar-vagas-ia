-- Radar de Vagas de IA: initial schema.
-- Runs once when the Postgres volume is created (see docker-compose.yml).

BEGIN;

-- Trigram index support, used later for text-similarity deduplication.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Where jobs come from. Only sources whose API, RSS or terms allow collection.
CREATE TABLE sources (
    id          SMALLSERIAL PRIMARY KEY,
    slug        TEXT NOT NULL UNIQUE,          -- e.g. 'remotive', 'arbeitnow'
    name        TEXT NOT NULL,
    kind        TEXT NOT NULL CHECK (kind IN ('api', 'rss', 'import')),
    base_url    TEXT,
    terms_note  TEXT,                          -- why collecting from it is allowed
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One row per job posting as collected, before any LLM processing.
CREATE TABLE jobs (
    id            BIGSERIAL PRIMARY KEY,
    source_id     SMALLINT NOT NULL REFERENCES sources(id),
    external_id   TEXT NOT NULL,               -- the job's id at the source
    url           TEXT NOT NULL,
    title         TEXT NOT NULL,
    company       TEXT,
    location      TEXT,
    description   TEXT NOT NULL,
    posted_at     TIMESTAMPTZ,
    collected_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- SHA-256 (hex) of the normalized title + company + description.
    -- Same hash = same content, even if it came from another source.
    content_hash  CHAR(64) NOT NULL,
    -- Filled when dedup finds this job is a repost of an earlier one.
    duplicate_of  BIGINT REFERENCES jobs(id),
    UNIQUE (source_id, external_id),
    CHECK (duplicate_of IS NULL OR duplicate_of <> id)
);

CREATE INDEX jobs_content_hash_idx ON jobs (content_hash);
CREATE INDEX jobs_posted_at_idx    ON jobs (posted_at);
CREATE INDEX jobs_title_trgm_idx   ON jobs USING gin (title gin_trgm_ops);

-- LLM output, keyed by content hash: this table IS the cache.
-- A job whose hash is already here is never sent to the LLM again.
CREATE TABLE extractions (
    content_hash     CHAR(64) PRIMARY KEY,
    model            TEXT NOT NULL,            -- e.g. 'claude-haiku-...'
    prompt_version   TEXT NOT NULL,            -- bump to know which rows used an old prompt
    seniority        TEXT CHECK (seniority IN ('intern', 'junior', 'mid', 'senior', 'lead', 'unknown')),
    work_mode        TEXT CHECK (work_mode IN ('remote', 'hybrid', 'onsite', 'unknown')),
    english_level    TEXT CHECK (english_level IN ('none', 'basic', 'intermediate', 'advanced', 'fluent', 'unknown')),
    salary_min       NUMERIC(12, 2),
    salary_max       NUMERIC(12, 2),
    salary_currency  CHAR(3),                  -- ISO 4217: 'BRL', 'USD'...
    salary_period    TEXT CHECK (salary_period IN ('hour', 'month', 'year')),
    is_data_ai       BOOLEAN,                  -- is this a data/AI role?
    raw              JSONB NOT NULL,           -- full validated JSON, for auditing
    input_tokens     INTEGER,
    output_tokens    INTEGER,
    extracted_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max)
);

-- Normalized skill names ('python', 'sql', 'pytorch'...).
CREATE TABLE skills (
    id    SERIAL PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE
);

-- Many-to-many: which skills each extraction mentions.
CREATE TABLE extraction_skills (
    content_hash  CHAR(64) NOT NULL REFERENCES extractions(content_hash) ON DELETE CASCADE,
    skill_id      INTEGER  NOT NULL REFERENCES skills(id),
    required      BOOLEAN  NOT NULL DEFAULT true,   -- false = "nice to have"
    PRIMARY KEY (content_hash, skill_id)
);

CREATE INDEX extraction_skills_skill_idx ON extraction_skills (skill_id);

-- Allowed sources. Terms still to be re-checked before the first collector is written.
INSERT INTO sources (slug, name, kind, base_url, terms_note) VALUES
    ('remotive',       'Remotive',                   'api',    'https://remotive.com/api/remote-jobs',        'Public API; terms ask for a link back to Remotive.'),
    ('arbeitnow',      'Arbeitnow',                  'api',    'https://www.arbeitnow.com/api/job-board-api', 'Free public job board API.'),
    ('remotar-import', 'Remotar (histórico manual)', 'import', 'https://remotar.com.br',                      'One-off import of a dataset the author collected manually.');

COMMIT;
