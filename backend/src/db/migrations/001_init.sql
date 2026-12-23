-- Initial schema for the skin-lesion classification research app.
-- Users own predictions; model_versions records deployable model metadata;
-- predictions store per-class scores as JSONB and do NOT retain images by default.
--
-- Note: gen_random_uuid() is built into PostgreSQL 13+ core, so we do NOT need
-- the pgcrypto extension (which some locked-down environments block).

CREATE TABLE IF NOT EXISTS users (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email          text NOT NULL UNIQUE,
  password_hash  text NOT NULL,
  display_name   text,
  role           text NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
  created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS model_versions (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name           text NOT NULL,
  version        text NOT NULL,
  architecture   text NOT NULL,
  is_active      boolean NOT NULL DEFAULT false,
  metrics        jsonb NOT NULL DEFAULT '{}'::jsonb,
  config         jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (name, version)
);

-- At most one active version at a time.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_model
  ON model_versions (is_active) WHERE is_active;

CREATE TABLE IF NOT EXISTS predictions (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id          uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  model_version_id uuid REFERENCES model_versions(id) ON DELETE SET NULL,
  top_class        text NOT NULL,
  confidence       double precision NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
  malignant_prob   double precision NOT NULL CHECK (malignant_prob >= 0 AND malignant_prob <= 1),
  urgency          text NOT NULL CHECK (urgency IN ('malignant-suspected', 'uncertain', 'likely-benign')),
  abstained        boolean NOT NULL DEFAULT false,
  scores           jsonb NOT NULL,
  -- image is NOT stored; optional short-lived thumbnail ref if retention enabled
  image_ref        text,
  created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS predictions_user_created_idx
  ON predictions (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS predictions_top_class_idx
  ON predictions (top_class);
