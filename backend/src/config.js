import 'dotenv/config';

function required(name, fallback) {
  const v = process.env[name] ?? fallback;
  if (v === undefined || v === '') {
    throw new Error(`Missing required env var: ${name} (see .env.example)`);
  }
  return v;
}

export const config = {
  env: process.env.NODE_ENV || 'development',
  port: Number(process.env.PORT || 4000),
  corsOrigins: (process.env.CORS_ORIGINS || 'http://localhost:4000')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean),
  ml: {
    url: process.env.ML_SERVICE_URL || 'http://127.0.0.1:8000',
    timeoutMs: Number(process.env.ML_TIMEOUT_MS || 15000),
  },
  jwt: {
    secret: required('JWT_SECRET', 'dev-only-insecure-secret'),
    expiresIn: process.env.JWT_EXPIRES_IN || '7d',
  },
  upload: {
    maxBytes: Number(process.env.MAX_UPLOAD_MB || 10) * 1024 * 1024,
  },
  isProd: (process.env.NODE_ENV || 'development') === 'production',
};
