import { query } from '../db/pool.js';
import { predictImage } from './mlClient.js';

/** Look up the active model version id (may be null if none registered). */
async function activeModelVersionId() {
  const { rows } = await query(
    'SELECT id FROM model_versions WHERE is_active = true LIMIT 1'
  );
  return rows[0]?.id || null;
}

/**
 * Full prediction flow: call the ML service, persist the record, return it.
 * The image bytes are NOT stored — only the derived scores.
 */
export async function createPrediction({ userId, buffer, filename, mimetype, explain = true }) {
  const result = await predictImage(buffer, { filename, mimetype, explain });
  const modelVersionId = await activeModelVersionId();

  const { rows } = await query(
    `INSERT INTO predictions
       (user_id, model_version_id, top_class, confidence, malignant_prob,
        urgency, abstained, scores)
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
     RETURNING id, top_class, confidence, malignant_prob, urgency, abstained,
               scores, created_at`,
    [
      userId,
      modelVersionId,
      result.top_class,
      result.confidence,
      result.malignant_prob,
      result.urgency,
      result.abstain,
      JSON.stringify(result.scores),
    ]
  );

  // Return the full model output (scores/ranked/gradcam) plus the stored id.
  return {
    id: rows[0].id,
    createdAt: rows[0].created_at,
    ...result,
    persisted: true,
  };
}

export async function getPredictionById({ id, userId }) {
  const { rows } = await query(
    `SELECT p.id, p.top_class, p.confidence, p.malignant_prob, p.urgency,
            p.abstained, p.scores, p.created_at,
            mv.name AS model_name, mv.version AS model_version
     FROM predictions p
     LEFT JOIN model_versions mv ON mv.id = p.model_version_id
     WHERE p.id = $1 AND p.user_id = $2`,
    [id, userId]
  );
  return rows[0] || null;
}

export async function listPredictions({ userId, limit = 20, offset = 0 }) {
  const { rows } = await query(
    `SELECT p.id, p.top_class, p.confidence, p.malignant_prob, p.urgency,
            p.abstained, p.created_at,
            mv.version AS model_version
     FROM predictions p
     LEFT JOIN model_versions mv ON mv.id = p.model_version_id
     WHERE p.user_id = $1
     ORDER BY p.created_at DESC
     LIMIT $2 OFFSET $3`,
    [userId, limit, offset]
  );
  const { rows: countRows } = await query(
    'SELECT count(*)::int AS total FROM predictions WHERE user_id = $1',
    [userId]
  );
  return { items: rows, total: countRows[0].total, limit, offset };
}

export async function userStats({ userId }) {
  const { rows } = await query(
    `SELECT top_class, count(*)::int AS n
     FROM predictions WHERE user_id = $1
     GROUP BY top_class ORDER BY n DESC`,
    [userId]
  );
  const { rows: totals } = await query(
    `SELECT count(*)::int AS total,
            count(*) FILTER (WHERE abstained)::int AS abstained,
            count(*) FILTER (WHERE urgency = 'malignant-suspected')::int AS flagged,
            avg(confidence)::float AS avg_confidence
     FROM predictions WHERE user_id = $1`,
    [userId]
  );
  return { distribution: rows, ...totals[0] };
}
