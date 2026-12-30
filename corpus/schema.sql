-- Original editions and immutable source evidence are distinct from extracted records.
CREATE TABLE IF NOT EXISTS works (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    creator TEXT
) STRICT;

CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    edition_year INTEGER,
    edition TEXT NOT NULL,
    creator TEXT,
    role TEXT NOT NULL,
    holding_institution TEXT,
    catalog_url TEXT,
    rights_note TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata_json))
) STRICT;

CREATE TABLE IF NOT EXISTS source_works (
    source_id INTEGER NOT NULL REFERENCES sources(id),
    work_id INTEGER NOT NULL REFERENCES works(id),
    PRIMARY KEY (source_id, work_id)
) STRICT;

CREATE TABLE IF NOT EXISTS source_files (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id),
    filename TEXT NOT NULL,
    volume_label TEXT,
    external_id TEXT,
    source_url TEXT,
    local_path TEXT NOT NULL UNIQUE,
    page_count INTEGER CHECK (page_count > 0),
    expected_bytes INTEGER CHECK (expected_bytes >= 0),
    expected_sha1 TEXT CHECK (length(expected_sha1) = 40),
    expected_sha256 TEXT CHECK (length(expected_sha256) = 64),
    observed_bytes INTEGER CHECK (observed_bytes >= 0),
    observed_sha256 TEXT CHECK (length(observed_sha256) = 64),
    status TEXT NOT NULL CHECK (status IN ('missing', 'partial', 'present', 'verified', 'invalid')),
    license_label TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata_json)),
    checked_at TEXT NOT NULL,
    UNIQUE (source_id, filename),
    CHECK (status <> 'verified' OR (observed_sha256 IS NOT NULL AND (expected_sha1 IS NOT NULL OR expected_sha256 IS NOT NULL)))
) STRICT;

-- A precise location within a PDF, archive member or source record. The key
-- is scoped to the original source file; coordinates and transforms live in metadata.
CREATE TABLE IF NOT EXISTS source_locations (
    id INTEGER PRIMARY KEY,
    source_file_id INTEGER NOT NULL REFERENCES source_files(id),
    source_sha256 TEXT NOT NULL CHECK (length(source_sha256) = 64),
    work_id INTEGER REFERENCES works(id),
    locator_key TEXT NOT NULL,
    pdf_page INTEGER CHECK (pdf_page > 0),
    printed_page TEXT,
    archive_member TEXT,
    catalog_identifier TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata_json)),
    UNIQUE (source_file_id, source_sha256, locator_key)
) STRICT;
-- Freeze the byte identity of extracted evidence, even if the download inventory
-- changes later. New locations must refer to the current complete local file.
CREATE TRIGGER IF NOT EXISTS source_location_digest_insert BEFORE INSERT ON source_locations
WHEN NOT EXISTS (SELECT 1 FROM source_files f WHERE f.id = NEW.source_file_id
    AND f.observed_sha256 = NEW.source_sha256 AND f.status IN ('verified', 'present'))
BEGIN SELECT RAISE(ABORT, 'source location must identify a complete local file by SHA-256'); END;
CREATE TRIGGER IF NOT EXISTS source_location_digest_update BEFORE UPDATE OF source_file_id, source_sha256 ON source_locations
WHEN OLD.source_file_id <> NEW.source_file_id OR OLD.source_sha256 <> NEW.source_sha256
BEGIN SELECT RAISE(ABORT, 'source location byte identity is immutable'); END;
CREATE INDEX IF NOT EXISTS source_locations_catalog_idx ON source_locations(source_file_id, catalog_identifier);

-- Asset files remain on disk. Multiple assets can derive from one observation.
-- The SHA-256 identifies exact bytes, not a historical seal identity.
CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY,
    source_location_id INTEGER NOT NULL REFERENCES source_locations(id),
    parent_asset_id INTEGER REFERENCES assets(id),
    role TEXT NOT NULL,
    path TEXT NOT NULL UNIQUE,
    media_type TEXT NOT NULL,
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    bytes INTEGER NOT NULL CHECK (bytes >= 0),
    width_px INTEGER CHECK (width_px > 0),
    height_px INTEGER CHECK (height_px > 0),
    metadata_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata_json)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, source_location_id),
    UNIQUE (id, sha256),
    CHECK (parent_asset_id IS NULL OR parent_asset_id <> id)
) STRICT;
CREATE INDEX IF NOT EXISTS assets_location_idx ON assets(source_location_id);
CREATE INDEX IF NOT EXISTS assets_hash_idx ON assets(sha256);

-- Unicode identities retain their exact binary spelling (including IVS).
-- Visually similar / historical characters are not folded together automatically.
CREATE TABLE IF NOT EXISTS characters (
    id INTEGER PRIMARY KEY,
    text TEXT NOT NULL UNIQUE COLLATE BINARY CHECK (length(text) > 0),
    metadata_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata_json))
) STRICT;
CREATE TABLE IF NOT EXISTS character_relationships (
    from_character_id INTEGER NOT NULL REFERENCES characters(id),
    to_character_id INTEGER NOT NULL REFERENCES characters(id),
    relationship TEXT NOT NULL,
    source_location_id INTEGER NOT NULL REFERENCES source_locations(id),
    status TEXT NOT NULL CHECK (status IN ('candidate', 'accepted', 'rejected')),
    note TEXT,
    PRIMARY KEY (from_character_id, to_character_id, relationship, source_location_id),
    CHECK (from_character_id <> to_character_id)
) STRICT;

-- A seal is a hypothesized/established artifact identity. An impression is a
-- source observation. Leave seal_id NULL until there is evidence for linking.
CREATE TABLE IF NOT EXISTS seals (
    id INTEGER PRIMARY KEY,
    preferred_label TEXT,
    period TEXT,
    seal_type TEXT,
    material TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata_json))
) STRICT;
CREATE TABLE IF NOT EXISTS seal_impressions (
    id INTEGER PRIMARY KEY,
    source_location_id INTEGER NOT NULL UNIQUE REFERENCES source_locations(id),
    seal_id INTEGER REFERENCES seals(id),
    identity_status TEXT NOT NULL DEFAULT 'unlinked' CHECK (identity_status IN ('unlinked', 'candidate', 'accepted')),
    identity_note TEXT,
    primary_asset_id INTEGER NOT NULL,
    script_style TEXT,
    carving_style TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata_json)),
    FOREIGN KEY (primary_asset_id, source_location_id) REFERENCES assets(id, source_location_id),
    CHECK ((seal_id IS NULL AND identity_status = 'unlinked') OR (seal_id IS NOT NULL AND identity_status IN ('candidate', 'accepted')))
) STRICT;
CREATE INDEX IF NOT EXISTS seal_impressions_seal_idx ON seal_impressions(seal_id);

-- A glyph is a source-observed graphic form, not a claim of global uniqueness.
CREATE TABLE IF NOT EXISTS glyphs (
    id INTEGER PRIMARY KEY,
    source_location_id INTEGER NOT NULL UNIQUE REFERENCES source_locations(id),
    impression_id INTEGER REFERENCES seal_impressions(id),
    primary_asset_id INTEGER NOT NULL,
    script_style TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metadata_json)),
    FOREIGN KEY (primary_asset_id, source_location_id) REFERENCES assets(id, source_location_id)
) STRICT;
CREATE INDEX IF NOT EXISTS glyphs_impression_idx ON glyphs(impression_id);

-- Multiple readings can coexist. Only one may be accepted at a time. Unknown
-- glyphs need not be assigned a character identity at all.
CREATE TABLE IF NOT EXISTS glyph_readings (
    id INTEGER PRIMARY KEY,
    glyph_id INTEGER NOT NULL REFERENCES glyphs(id),
    character_id INTEGER NOT NULL REFERENCES characters(id),
    evidence_location_id INTEGER REFERENCES source_locations(id),
    method TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'candidate' CHECK (status IN ('candidate', 'accepted', 'rejected')),
    confidence REAL CHECK (confidence BETWEEN 0 AND 1),
    reviewer TEXT,
    note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) STRICT;
CREATE INDEX IF NOT EXISTS glyph_readings_character_idx ON glyph_readings(character_id, status, glyph_id);
CREATE UNIQUE INDEX IF NOT EXISTS glyph_readings_one_accepted ON glyph_readings(glyph_id) WHERE status = 'accepted';

-- Preserve literal readings, including source placeholders and uncertain text.
-- Token positions encode reading order, never geometric position on the seal.
CREATE TABLE IF NOT EXISTS seal_transcriptions (
    id INTEGER PRIMARY KEY,
    impression_id INTEGER NOT NULL REFERENCES seal_impressions(id),
    text TEXT NOT NULL CHECK (length(text) > 0),
    evidence_location_id INTEGER REFERENCES source_locations(id),
    method TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'candidate' CHECK (status IN ('candidate', 'accepted', 'rejected')),
    confidence REAL CHECK (confidence BETWEEN 0 AND 1),
    reviewer TEXT,
    note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
        CHECK (verification_status IN ('unverified','provisional_consensus','adjudicated_provisional','human_verified')),
    provenance_ref TEXT,
    UNIQUE (id, impression_id)
) STRICT;
CREATE INDEX IF NOT EXISTS seal_transcriptions_text_idx ON seal_transcriptions(text, status);
CREATE UNIQUE INDEX IF NOT EXISTS seal_transcriptions_one_accepted ON seal_transcriptions(impression_id) WHERE status = 'accepted';
CREATE TABLE IF NOT EXISTS transcription_tokens (
    transcription_id INTEGER NOT NULL REFERENCES seal_transcriptions(id),
    position INTEGER NOT NULL CHECK (position > 0),
    surface_text TEXT NOT NULL CHECK (length(surface_text) > 0),
    character_id INTEGER REFERENCES characters(id),
    glyph_id INTEGER REFERENCES glyphs(id),
    PRIMARY KEY (transcription_id, position)
) STRICT;
CREATE INDEX IF NOT EXISTS transcription_tokens_character_idx ON transcription_tokens(character_id, transcription_id);

-- Do not accidentally link a reading-position token to a glyph from another seal.
CREATE TRIGGER IF NOT EXISTS transcription_glyph_insert BEFORE INSERT ON transcription_tokens
WHEN NEW.glyph_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM glyphs g JOIN seal_transcriptions t ON t.impression_id = g.impression_id
    WHERE g.id = NEW.glyph_id AND t.id = NEW.transcription_id
)
BEGIN SELECT RAISE(ABORT, 'token glyph must belong to the transcribed impression'); END;
CREATE TRIGGER IF NOT EXISTS transcription_glyph_update BEFORE UPDATE ON transcription_tokens
WHEN NEW.glyph_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM glyphs g JOIN seal_transcriptions t ON t.impression_id = g.impression_id
    WHERE g.id = NEW.glyph_id AND t.id = NEW.transcription_id
)
BEGIN SELECT RAISE(ABORT, 'token glyph must belong to the transcribed impression'); END;
CREATE TRIGGER IF NOT EXISTS glyph_impression_update BEFORE UPDATE OF impression_id ON glyphs
WHEN EXISTS (
    SELECT 1 FROM transcription_tokens tok JOIN seal_transcriptions t ON t.id = tok.transcription_id
    WHERE tok.glyph_id = OLD.id AND t.impression_id IS NOT NEW.impression_id
)
BEGIN SELECT RAISE(ABORT, 'cannot move glyph away from its linked transcription'); END;
CREATE TRIGGER IF NOT EXISTS transcription_impression_update BEFORE UPDATE OF impression_id ON seal_transcriptions
WHEN EXISTS (
    SELECT 1 FROM transcription_tokens tok JOIN glyphs g ON g.id = tok.glyph_id
    WHERE tok.transcription_id = OLD.id AND g.impression_id IS NOT NEW.impression_id
)
BEGIN SELECT RAISE(ABORT, 'cannot move transcription away from its linked glyphs'); END;

-- Future visual retrieval: model/revision/preprocessing defines the embedding
-- space. Exact input hash prevents silently attaching a stale vector to new bytes.
-- Float32 little-endian BLOBs are portable; an ANN index can be built separately.
CREATE TABLE IF NOT EXISTS embedding_models (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    model_name TEXT NOT NULL,
    revision TEXT NOT NULL,
    preprocessing_json TEXT NOT NULL CHECK (json_valid(preprocessing_json)),
    dimensions INTEGER NOT NULL CHECK (dimensions > 0),
    distance_metric TEXT NOT NULL CHECK (distance_metric IN ('cosine', 'l2', 'dot')),
    normalized INTEGER NOT NULL CHECK (normalized IN (0, 1)),
    UNIQUE (id, dimensions)
) STRICT;
CREATE TABLE IF NOT EXISTS asset_embeddings (
    asset_id INTEGER NOT NULL,
    asset_sha256 TEXT NOT NULL,
    model_id INTEGER NOT NULL,
    dimensions INTEGER NOT NULL,
    vector BLOB NOT NULL CHECK (length(vector) = dimensions * 4),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (asset_id, model_id),
    FOREIGN KEY (asset_id, asset_sha256) REFERENCES assets(id, sha256),
    FOREIGN KEY (model_id, dimensions) REFERENCES embedding_models(id, dimensions)
) STRICT;
CREATE INDEX IF NOT EXISTS asset_embeddings_model_idx ON asset_embeddings(model_id);
CREATE TRIGGER IF NOT EXISTS embedding_model_frozen BEFORE UPDATE OF model_name, revision, preprocessing_json, dimensions, distance_metric, normalized ON embedding_models
WHEN EXISTS (SELECT 1 FROM asset_embeddings WHERE model_id = OLD.id)
AND (NEW.model_name <> OLD.model_name OR NEW.revision <> OLD.revision OR NEW.preprocessing_json <> OLD.preprocessing_json
    OR NEW.dimensions <> OLD.dimensions OR NEW.distance_metric <> OLD.distance_metric OR NEW.normalized <> OLD.normalized)
BEGIN SELECT RAISE(ABORT, 'create a new embedding model version instead'); END;

-- Indexed exact-character search, with candidacy explicit in results.
CREATE VIEW IF NOT EXISTS glyph_character_index AS
SELECT c.text AS character, g.id AS glyph_id, g.primary_asset_id AS asset_id,
       g.impression_id, g.source_location_id, r.status, r.method, r.confidence
FROM characters c JOIN glyph_readings r ON r.character_id = c.id
JOIN glyphs g ON g.id = r.glyph_id WHERE r.status <> 'rejected';
CREATE VIEW IF NOT EXISTS seal_character_index AS
SELECT c.text AS character, t.impression_id, t.id AS transcription_id,
       tok.position, tok.glyph_id, t.status, t.method, t.confidence,
       t.verification_status
FROM characters c JOIN transcription_tokens tok ON tok.character_id = c.id
JOIN seal_transcriptions t ON t.id = tok.transcription_id WHERE t.status <> 'rejected';
CREATE VIEW IF NOT EXISTS source_inventory AS
SELECT s.slug, s.title, COUNT(f.id) AS files,
       SUM(CASE WHEN f.status = 'verified' THEN 1 ELSE 0 END) AS verified,
       SUM(CASE WHEN f.status = 'present' THEN 1 ELSE 0 END) AS present,
       SUM(CASE WHEN f.status = 'partial' THEN 1 ELSE 0 END) AS partial,
       SUM(CASE WHEN f.status = 'missing' THEN 1 ELSE 0 END) AS missing,
       SUM(CASE WHEN f.status = 'invalid' THEN 1 ELSE 0 END) AS invalid
FROM sources s LEFT JOIN source_files f ON f.source_id = s.id GROUP BY s.id;
