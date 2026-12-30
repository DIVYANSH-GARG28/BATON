# BATON 2.0 — Deployment & Operations Runbook

## 1. Environment Configuration
Copy `.env.example` to `.env` and set:
- `APP_ENV=production`
- `JWT_SECRET_KEY` (minimum 32 random bytes)
- `DATABASE_URL` (managed PostgreSQL 16+ with TLS)
- `CORS_ORIGINS` (exact production frontend origin)
- `COOKIE_SECURE=true`
- `S3_ENDPOINT_URL`, `S3_BUCKET_NAME`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`
- `LLM_API_KEY` (optional; app returns `AI_UNAVAILABLE` if unset)

## 2. Database Migrations
```bash
cd backend
alembic upgrade head
```

## 3. Backup & Restore
- **Backup**: `pg_dump -Fc "$DATABASE_URL" > baton_backup_$(date +%F).dump`
- **Restore**: `pg_restore -d "$DATABASE_URL" --clean --if-exists baton_backup_YYYY-MM-DD.dump`

## 4. Rollback Procedure
1. Stop incoming traffic / switch load balancer to previous container image.
2. If a migration must be reverted: `alembic downgrade -1`.
3. Verify `/health` returns `200 {"status": "ok", "database": "connected"}`.
