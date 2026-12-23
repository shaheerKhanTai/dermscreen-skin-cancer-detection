import 'dotenv/config';
import pg from 'pg';

const { Pool } = pg;

// Prefer a single DATABASE_URL; fall back to discrete PG* variables.
const pool = new Pool(
  process.env.DATABASE_URL
    ? {
        connectionString: process.env.DATABASE_URL,
        max: 10,
        idleTimeoutMillis: 30_000,
      }
    : {
        host: process.env.PGHOST || 'localhost',
        port: Number(process.env.PGPORT || 5432),
        user: process.env.PGUSER || 'postgres',
        password: process.env.PGPASSWORD || 'postgres',
        database: process.env.PGDATABASE || 'skin_cancer',
        max: 10,
        idleTimeoutMillis: 30_000,
      }
);

pool.on('error', (err) => {
  console.error('[db] idle client error', err.message);
});

/** Run a single parameterized query. */
export function query(text, params) {
  return pool.query(text, params);
}

/** Run several statements inside a transaction; auto-rollback on error. */
export async function withTransaction(fn) {
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const result = await fn(client);
    await client.query('COMMIT');
    return result;
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

export async function healthCheck() {
  const { rows } = await query('SELECT 1 AS ok');
  return rows[0]?.ok === 1;
}

export default pool;
