import { Router } from 'express';
import { asyncHandler } from '../middleware/error.js';
import { query } from '../db/pool.js';
import { mlHealth, mlModelInfo } from '../services/mlClient.js';

const router = Router();

/** Liveness + dependencies (DB, ML service). */
router.get(
  '/',
  asyncHandler(async (_req, res) => {
    const [ml, db] = await Promise.all([
      mlHealth(),
      query('SELECT 1 AS ok').then(() => true).catch(() => false),
    ]);
    const ok = ml.ok && db;
    res.status(ok ? 200 : 503).json({
      status: ok ? 'ok' : 'degraded',
      db,
      ml,
    });
  })
);

/** Model metadata proxied from the inference service. */
router.get(
  '/model',
  asyncHandler(async (_req, res) => {
    res.json(await mlModelInfo());
  })
);

/** Active model version + stored metrics from the DB (for the dashboard). */
router.get(
  '/model/metrics',
  asyncHandler(async (_req, res) => {
    const { rows } = await query(
      `SELECT name, version, architecture, metrics, config, created_at
       FROM model_versions WHERE is_active = true LIMIT 1`
    );
    res.json({ active: rows[0] || null });
  })
);

export default router;
