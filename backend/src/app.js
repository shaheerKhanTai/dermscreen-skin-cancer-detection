import express from 'express';
import helmet from 'helmet';
import cors from 'cors';
import morgan from 'morgan';
import rateLimit from 'express-rate-limit';
import { config } from './config.js';
import { notFoundHandler, errorHandler } from './middleware/error.js';
import authRoutes from './routes/authRoutes.js';
import predictionRoutes from './routes/predictionRoutes.js';
import healthRoutes from './routes/healthRoutes.js';
import staticFrontend from './middleware/static.js';

export function createApp() {
  const app = express();

  app.use(
    helmet({
      crossOriginResourcePolicy: { policy: 'cross-origin' },
      contentSecurityPolicy: false, // static frontend loads Tailwind CDN + Chart.js
    })
  );
  app.use(
    cors({
      origin: (origin, cb) => {
        // allow same-origin / non-browser requests, and whitelisted origins
        if (!origin || config.corsOrigins.includes(origin)) return cb(null, true);
        cb(new Error('Not allowed by CORS'));
      },
    })
  );
  app.use(express.json({ limit: '1mb' }));
  app.use(morgan(config.isProd ? 'combined' : 'dev'));

  // Global rate limit; prediction endpoint has a stricter one inside its router.
  app.use(
    rateLimit({
      windowMs: 60_000,
      limit: 120,
      standardHeaders: 'draft-7',
      legacyHeaders: false,
    })
  );

  app.use('/api/health', healthRoutes);
  app.use('/api/auth', authRoutes);
  app.use('/api/predictions', predictionRoutes);

  // Static frontend (same origin as the API → no CORS needed in the browser).
  app.use(staticFrontend);

  app.use(notFoundHandler);
  app.use(errorHandler);
  return app;
}
