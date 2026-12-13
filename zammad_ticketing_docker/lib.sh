# Shared by start_docker.sh, stop_docker.sh, seed/seed.sh and tests/run_tests.sh (sourced).

ZD_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ ! -f "$ZD_DIR/.env" ]; then
  cp "$ZD_DIR/.env.example" "$ZD_DIR/.env"
  echo "Created .env from .env.example"
fi
set -a
# shellcheck disable=SC1091
. "$ZD_DIR/.env"
# shellcheck disable=SC1091
[ -f "$ZD_DIR/secrets.env" ] && . "$ZD_DIR/secrets.env"
set +a

ZAMMAD_LOCAL_URL="http://localhost:${ZAMMAD_HOST_PORT:-8090}"

compose() {
  local files=(-f "$ZD_DIR/docker-compose.yml")
  if [ "${CMP_JOIN_APP_NETWORK:-false}" = "true" ]; then
    files+=(-f "$ZD_DIR/docker-compose.app-network.yml")
  fi
  docker compose --project-directory "$ZD_DIR" --env-file "$ZD_DIR/.env" "${files[@]}" "$@"
}

# Sets or replaces KEY=value in secrets.env (mode 600).
secret_set() {
  local key="$1" value="$2" file="$ZD_DIR/secrets.env"
  touch "$file" && chmod 600 "$file"
  grep -v "^${key}=" "$file" > "$file.tmp" || true
  printf '%s=%s\n' "$key" "$value" >> "$file.tmp"
  mv "$file.tmp" "$file" && chmod 600 "$file"
  export "$key=$value"
}

random_secret() {
  head -c 32 /dev/urandom | base64 | tr -d '/+=\n' | head -c 40
}

# Waits until a URL answers 2xx/3xx; $1 url, $2 seconds.
wait_for_url() {
  local url="$1" limit="${2:-600}" start=$SECONDS
  until curl -fsS -o /dev/null "$url" 2>/dev/null; do
    if (( SECONDS - start > limit )); then
      echo "Timed out after ${limit}s waiting for $url" >&2
      return 1
    fi
    sleep 5
  done
}
