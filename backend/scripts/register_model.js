/**
 * Register a trained model version + its evaluation metrics in PostgreSQL so the
 * dashboard and predictions can reference it.
 *
 * Usage:
 *   node scripts/register_model.js <run-name>
 *   # reads ml/models/config/<run-name>.json and ml/models/metrics/<run-name>.json
 *
 * Marks the new version active and deactivates older ones.
 */
import 'dotenv/config';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { withTransaction } from '../src/db/pool.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(__dirname, '..', '..');

function readJson(p) {
  return JSON.parse(readFileSync(p, 'utf8'));
}

async function main() {
  const runName = process.argv[2];
  if (!runName) {
    console.error('usage: node scripts/register_model.js <run-name>');
    process.exit(1);
  }
  const cfgPath = path.join(ROOT, 'ml', 'models', 'config', `${runName}.json`);
  const metricsPath = path.join(ROOT, 'ml', 'models', 'metrics', `${runName}.json`);

  const cfg = readJson(cfgPath);
  const full = readJson(metricsPath); // { config, val, test, class_weights }

  await withTransaction(async (client) => {
    // deactivate previous
    await client.query('UPDATE model_versions SET is_active = false WHERE is_active = true');
    const { rows } = await client.query(
      `INSERT INTO model_versions (name, version, architecture, is_active, metrics, config)
       VALUES ($1, $2, $3, true, $4, $5)
       ON CONFLICT (name, version)
       DO UPDATE SET metrics = EXCLUDED.metrics, config = EXCLUDED.config, is_active = true
       RETURNING id`,
      [
        cfg.arch,
        runName,
        cfg.arch,
        JSON.stringify({ test: full.test, val: full.val, class_weights: full.class_weights }),
        JSON.stringify(cfg),
      ]
    );
    console.log(`registered ${cfg.arch}@${runName} -> ${rows[0].id} (active)`);
  });
  process.exit(0);
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
