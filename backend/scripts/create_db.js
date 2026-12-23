/**
 * Create the application database if it does not already exist, using the
 * credentials from backend/.env (so the password never has to be typed on a
 * command line). Connects to the default `postgres` maintenance database.
 *
 * Usage:  node scripts/create_db.js
 */
import 'dotenv/config';
import pg from 'pg';

const { Client } = pg;

const target = process.env.PGDATABASE || 'skin_cancer';

const baseConfig = process.env.DATABASE_URL
  ? { connectionString: process.env.DATABASE_URL }
  : {
      host: process.env.PGHOST || 'localhost',
      port: Number(process.env.PGPORT || 5432),
      user: process.env.PGUSER || 'postgres',
      password: process.env.PGPASSWORD,
    };

async function main() {
  // Connect to the maintenance DB to issue CREATE DATABASE.
  const adminDb = 'postgres';
  const client = new Client({ ...baseConfig, database: adminDb });
  await client.connect();

  const exists = await client.query('SELECT 1 FROM pg_database WHERE datname = $1', [target]);
  if (exists.rowCount > 0) {
    console.log(`database "${target}" already exists — nothing to do.`);
  } else {
    // Identifier can't be parameterized; quote it safely.
    const safe = '"' + target.replace(/"/g, '""') + '"';
    await client.query(`CREATE DATABASE ${safe}`);
    console.log(`created database "${target}".`);
  }
  await client.end();
}

main().catch((e) => {
  // Give an actionable message without printing the password.
  if (/password authentication failed/i.test(e.message)) {
    console.error('✗ Authentication failed. Check PGUSER / PGPASSWORD in backend/.env.');
  } else if (/does not exist/i.test(e.message) && /database/i.test(e.message)) {
    console.error(`✗ Maintenance database "${'postgres'}" not found. Is this a fresh install? Try pgAdmin.`);
  } else {
    console.error('✗', e.message);
  }
  process.exit(1);
});
