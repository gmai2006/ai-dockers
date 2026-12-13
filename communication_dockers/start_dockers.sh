#!/usr/bin/env bash
# Start Mailpit and Buggregator and wait until both are healthy.
set -euo pipefail
cd "$(dirname "$0")"
[[ -f .env ]] && set -a && . ./.env && set +a
docker compose up -d --wait
echo "Mailpit      SMTP localhost:${MAILPIT_SMTP_PORT:-1026}   UI http://localhost:${MAILPIT_UI_PORT:-8026}"
echo "Buggregator  http://localhost:${BUGGREGATOR_PORT:-8027}   (SMS: POST /sms/twilio)"
