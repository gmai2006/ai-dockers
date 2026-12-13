#!/usr/bin/env bash
# Stop Mailpit and Buggregator (the messages they hold are lost). Other apps lose their sinks too.
set -euo pipefail
cd "$(dirname "$0")"
docker compose down
