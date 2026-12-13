#!/usr/bin/env bash
# Seeds and configures the local Zammad (idempotent; start_docker.sh runs it).
#   1. users and tokens (seed/cmp_seed.rb users) -> secrets.env
#   2. the help desk objects of infra/helpdesk/zammad_configure.py (calendars, groups Tier 1/2,
#      Security, priorities S1-S4, one organization per agency, SLAs, the webhook and trigger)
#   3. group access for the seeded users (seed/cmp_seed.rb groups)
#   4. prints the app's environment variables
set -euo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

[ -n "${ZAMMAD_WEBHOOK_SECRET:-}" ] || secret_set ZAMMAD_WEBHOOK_SECRET "$(random_secret)"
[ -n "${CMP_ADMIN_PASSWORD:-}" ]    || secret_set CMP_ADMIN_PASSWORD "$(random_secret)"
[ -n "${CMP_AGENT_PASSWORD:-}" ]    || secret_set CMP_AGENT_PASSWORD "$(random_secret)"

rails_seed() {
  compose exec -T \
    -e CMP_ADMIN_EMAIL="$CMP_ADMIN_EMAIL" -e CMP_AGENT_EMAIL="$CMP_AGENT_EMAIL" \
    -e CMP_ADMIN_PASSWORD="$CMP_ADMIN_PASSWORD" -e CMP_AGENT_PASSWORD="$CMP_AGENT_PASSWORD" \
    -e CMP_FQDN="localhost:${ZAMMAD_HOST_PORT:-8090}" \
    zammad-railsserver bundle exec rails r /opt/zammad/contrib/cmp/cmp_seed.rb "$1"
}

echo "== 1/4 Users and API tokens"
out="$(rails_seed users)"
admin_token="$(grep -oP '^CMP_ADMIN_TOKEN=\K.*' <<<"$out" || true)"
agent_token="$(grep -oP '^CMP_AGENT_TOKEN=\K.*' <<<"$out" || true)"
if [ -z "$admin_token" ] || [ -z "$agent_token" ]; then
  echo "The seed printed no tokens:" >&2
  echo "$out" >&2
  exit 1
fi
secret_set ZAMMAD_ADMIN_TOKEN "$admin_token"
secret_set ZAMMAD_TOKEN "$agent_token"
echo "   $CMP_ADMIN_EMAIL (Admin, Agent) and $CMP_AGENT_EMAIL (Agent); tokens in secrets.env"

echo "== 2/4 zammad_configure.py (webhook -> $CMP_WEBHOOK_URL)"
configure="$CMP_PROJECT_DIR/infra/helpdesk/zammad_configure.py"
if [ ! -f "$configure" ]; then
  echo "Not found: $configure (set CMP_PROJECT_DIR in .env)" >&2
  exit 1
fi
agency_args=()
IFS=',' read -ra agencies <<<"$CMP_AGENCIES"
for a in "${agencies[@]}"; do agency_args+=(--agency "$a"); done
ZAMMAD_URL="$ZAMMAD_LOCAL_URL" ZAMMAD_ADMIN_TOKEN="$ZAMMAD_ADMIN_TOKEN" \
  ZAMMAD_WEBHOOK_SECRET="$ZAMMAD_WEBHOOK_SECRET" \
  python3 -I "$configure" --webhook-url "$CMP_WEBHOOK_URL" "${agency_args[@]}"
echo "   configured"

echo "== 3/4 Group access"
rails_seed groups | grep '^CMP_' || true

echo "== 4/4 For the app (application.yml support.zammad.*)"
if [ "${CMP_JOIN_APP_NETWORK:-false}" = "true" ]; then app_url="http://zammad-nginx:8080"; else app_url="$ZAMMAD_LOCAL_URL"; fi
cat <<EOF
   ZAMMAD_URL=$app_url
   ZAMMAD_TOKEN=<ZAMMAD_TOKEN in $ZD_DIR/secrets.env>
   ZAMMAD_GROUP=Tier 1
   ZAMMAD_WEBHOOK_SECRET=<ZAMMAD_WEBHOOK_SECRET in $ZD_DIR/secrets.env>
   Web UI: $ZAMMAD_LOCAL_URL  sign in as $CMP_ADMIN_EMAIL (password: CMP_ADMIN_PASSWORD in secrets.env)
EOF
