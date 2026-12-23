import { ZodError } from 'zod';
import { AppError } from '../utils/errors.js';
import { config } from '../config.js';

/** Wrap async route handlers so rejections reach the error middleware. */
export const asyncHandler = (fn) => (req, res, next) =>
  Promise.resolve(fn(req, res, next)).catch(next);

export function notFoundHandler(req, res) {
  res.status(404).json({ error: 'Not found' });
}

// eslint-disable-next-line no-unused-vars
export function errorHandler(err, req, res, next) {
  if (err instanceof ZodError) {
    return res.status(400).json({
      error: 'Validation failed',
      issues: err.issues.map((i) => ({ path: i.path.join('.'), message: i.message })),
    });
  }
  if (err instanceof AppError) {
    return res.status(err.statusCode).json({
      error: err.message,
      ...(err.details ? { details: err.details } : {}),
    });
  }
  // Multer / upload errors (2.x uses MulterError with a .code)
  if (err?.name === 'MulterError' || err?.code?.startsWith?.('LIMIT_')) {
    if (err.code === 'LIMIT_FILE_SIZE') {
      return res.status(413).json({ error: 'File too large' });
    }
    if (err.code === 'LIMIT_FILE_COUNT' || err.code === 'LIMIT_UNEXPECTED_FILE') {
      return res.status(400).json({ error: 'Unexpected file upload (use one field named "image")' });
    }
    return res.status(400).json({ error: 'Upload error' });
  }
  // Our fileFilter rejects non-images with a plain Error.
  if (err?.message === 'Only image uploads are allowed') {
    return res.status(415).json({ error: 'Only image uploads are allowed' });
  }
  // Database connectivity / auth failures are a service problem (503), and we
  // must never echo driver internals (e.g. the DB username) to the client.
  if (isDbConnectionError(err)) {
    console.error('[db] connection error:', err.code || err.message);
    return res.status(503).json({ error: 'Database unavailable' });
  }
  // Never leak internals / stack / paths to clients in production.
  console.error('[error]', err);
  const message = config.isProd ? 'Internal server error' : err.message || 'Internal server error';
  return res.status(500).json({ error: message });
}

/** PostgreSQL connectivity/auth errors surfaced by the pg driver. */
function isDbConnectionError(err) {
  // pg uses SQLSTATE-ish codes; 28P01 = invalid_password, 28000 = invalid auth,
  // 3D000 = invalid db, ECONNREFUSED/ETIMEDOUT/ENOTFOUND from the socket layer.
  const codes = new Set(['28P01', '28000', '3D000', '57P03', 'ECONNREFUSED', 'ETIMEDOUT', 'ENOTFOUND', 'EHOSTUNREACH']);
  if (err?.code && codes.has(err.code)) return true;
  // node-postgres wraps connection failures with the generic message below.
  return typeof err?.message === 'string' &&
    /password authentication failed|connection refused|does not exist|terminating connection|ECONNREFUSED|timeout expired|Connection terminated/i.test(err.message);
}
