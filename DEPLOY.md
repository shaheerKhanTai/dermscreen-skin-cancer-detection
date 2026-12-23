# Deployment & operations notes

## Local development (three processes)

| # | Process | Command | URL |
|---|---|---|---|
| 1 | PostgreSQL | (system service) | :5432 |
| 2 | FastAPI inference | `app\run_service.bat` | :8000 (internal) |
| 3 | Express API + frontend | `cd backend; npm start` | http://localhost:4000 |

The browser only ever talks to :4000. Express proxies image bytes to :8000.

## Production hardening checklist

- [ ] Run FastAPI on `127.0.0.1` only (never public); put Express behind a reverse proxy (nginx/Caddy) with TLS.
- [ ] Set a strong `JWT_SECRET`; rotate it if leaked.
- [ ] Use `NODE_ENV=production` (hides internal error messages).
- [ ] Point `DATABASE_URL` at a managed Postgres; enable backups; do not use the `postgres` superuser for the app — create a least-privilege role.
- [ ] Set `CORS_ORIGINS` to your real frontend origin(s) only.
- [ ] Serve the model from a volume; pick the checkpoint via `SKIN_MODEL_CHECKPOINT`.
- [ ] Add request logging + metrics (the API already logs via morgan).
- [ ] Images are not persisted by default — keep it that way unless you add explicit consent + retention.

## Database roles (recommended for production)

```sql
CREATE ROLE skc_app LOGIN PASSWORD '...';
GRANT CONNECT ON DATABASE skin_cancer TO skc_app;
GRANT USAGE ON SCHEMA public TO skc_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO skc_app;
```

## Model updates

1. Train (Colab notebook or locally) → `ml/models/<run>.pt` + `ml/models/metrics/<run>.json`.
2. Copy the winning checkpoint to the path `SKIN_MODEL_CHECKPOINT` points at (and restart the inference service).
3. Register metrics for the dashboard: `node backend/scripts/register_model.js <run>`.

## GPU

The inference service and training both use CUDA automatically if available
(`torch.cuda.is_available()`). Set `SKIN_DEVICE=cuda` for the service.
