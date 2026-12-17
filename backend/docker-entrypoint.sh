#!/bin/sh
set -eu

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "Running database migrations..."
  alembic upgrade head
fi

if [ "${SEED_ON_START:-false}" = "true" ]; then
  echo "Seeding roles and super admin..."
  python -m app.scripts.seed \
    --super-email "${SUPER_ADMIN_EMAIL:-superadmin@school360.ai}" \
    --super-password "${SUPER_ADMIN_PASSWORD:-SuperAdmin123!}" \
    --super-name "${SUPER_ADMIN_NAME:-Platform Super Admin}"
fi

exec "$@"
