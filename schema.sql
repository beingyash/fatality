CREATE TABLE IF NOT EXISTS death_counts (
    id BIGSERIAL PRIMARY KEY,
    date DATE,
    year INTEGER NOT NULL,
    month INTEGER,
    day INTEGER,
    state TEXT NOT NULL,
    district TEXT,
    region TEXT,
    gender TEXT,
    age_group TEXT,
    cause TEXT,
    event TEXT,
    value NUMERIC NOT NULL,
    unit TEXT,
    source TEXT NOT NULL,
    fetched_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dc_year ON death_counts(year);
CREATE INDEX IF NOT EXISTS idx_dc_state ON death_counts(state);
CREATE INDEX IF NOT EXISTS idx_dc_source ON death_counts(source);
