import bcrypt from 'bcryptjs';
import { query } from '../db/pool.js';
import { signToken } from '../middleware/auth.js';
import { conflict, unauthorized } from '../utils/errors.js';

const ROUNDS = 12;

function publicUser(row) {
  return { id: row.id, email: row.email, displayName: row.display_name, role: row.role };
}

export async function register({ email, password, displayName }) {
  const existing = await query('SELECT id FROM users WHERE email = $1', [email.toLowerCase()]);
  if (existing.rowCount > 0) throw conflict('An account with that email already exists');

  const passwordHash = await bcrypt.hash(password, ROUNDS);
  const { rows } = await query(
    `INSERT INTO users (email, password_hash, display_name)
     VALUES ($1, $2, $3)
     RETURNING id, email, display_name, role`,
    [email.toLowerCase(), passwordHash, displayName || null]
  );
  const user = publicUser(rows[0]);
  return { user, token: signToken(rows[0]) };
}

export async function login({ email, password }) {
  const { rows } = await query(
    'SELECT id, email, password_hash, display_name, role FROM users WHERE email = $1',
    [email.toLowerCase()]
  );
  if (rows.length === 0) throw unauthorized('Invalid email or password');
  const ok = await bcrypt.compare(password, rows[0].password_hash);
  if (!ok) throw unauthorized('Invalid email or password');
  const user = publicUser(rows[0]);
  return { user, token: signToken(rows[0]) };
}

export async function getUserById(id) {
  const { rows } = await query(
    'SELECT id, email, display_name, role FROM users WHERE id = $1',
    [id]
  );
  return rows[0] ? publicUser(rows[0]) : null;
}
